// SPDX-License-Identifier: GPL-2.0
/*
 * cortex_perf - performance & thermal helper (fixed version)
 *
 * Perubahan utama:
 *  - Frekuensi diatur lewat freq_qos (butuh kernel >= 5.4), bukan
 *    cpufreq_driver_target(). Mode normal tidak lagi memaksa frekuensi.
 *  - Input handler tidak pernah sleep; semua kerja berat di workqueue.
 *  - Urutan init/exit dan error path dibenahi.
 *  - throttle_temp sekarang benar-benar berfungsi.
 *  - Mapping CPU lewat module param (cek related_cpus di sysfs!).
 */
#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/version.h>
#include <linux/cpufreq.h>
#include <linux/pm_qos.h>
#include <linux/thermal.h>
#include <linux/workqueue.h>
#include <linux/input.h>
#include <linux/kobject.h>
#include <linux/sysfs.h>
#include <linux/mutex.h>
#include <linux/atomic.h>
#include <linux/slab.h>
#include <linux/fs.h>

#if LINUX_VERSION_CODE < KERNEL_VERSION(5, 10, 0)
#define sysfs_emit(buf, fmt, ...) scnprintf(buf, PAGE_SIZE, fmt, ##__VA_ARGS__)
#endif

#define MOD                 "cortex_perf"
#define THERMAL_POLL_MS     300
#define INPUT_BOOST_MS      1200
#define TEMP_HYSTERESIS     5000
#define TEMP_DEFAULT_THR    85000

/* Cek: ls /sys/devices/system/cpu/cpufreq/policy*; cat policy*/related_cpus */
static int little_cpu = 0;
static int big_cpu = 6;
module_param(little_cpu, int, 0444);
module_param(big_cpu, int, 0444);

enum thermal_state {
	STATE_NORMAL = 0,
	STATE_WARN,
	STATE_THROTTLE,
};

static DEFINE_MUTEX(perf_lock);

static atomic_t gaming_mode   = ATOMIC_INIT(0);
static atomic_t input_boosted = ATOMIC_INIT(0);
static atomic_t current_temp  = ATOMIC_INIT(0);
static atomic_t cur_state     = ATOMIC_INIT(STATE_NORMAL);
static unsigned int throttle_temp = TEMP_DEFAULT_THR;

static struct workqueue_struct *perf_wq;
static struct delayed_work thermal_work;
static struct delayed_work boost_expire_work;
static struct work_struct  boost_start_work;
static struct thermal_zone_device *cached_tz;

struct cluster {
	int cpu;
	struct cpufreq_policy *policy;
	struct freq_qos_request min_req;
	struct freq_qos_request max_req;
	unsigned int hw_min, hw_max;	/* kHz */
	unsigned int warn_pct;
	unsigned int throttle_pct;
	unsigned int boost_pct;
	bool ready;
};

static struct cluster clusters[2] = {
	/* little */ { .warn_pct = 80, .throttle_pct = 67, .boost_pct = 100 },
	/* big    */ { .warn_pct = 85, .throttle_pct = 70, .boost_pct = 100 },
};
#define LITTLE (&clusters[0])
#define BIG    (&clusters[1])

static int cluster_init(struct cluster *c, int cpu)
{
	int ret;

	c->cpu = cpu;
	c->policy = cpufreq_cpu_get(cpu);
	if (!c->policy)
		return -ENODEV;

	c->hw_min = c->policy->cpuinfo.min_freq;
	c->hw_max = c->policy->cpuinfo.max_freq;

	ret = freq_qos_add_request(&c->policy->constraints, &c->min_req,
				   FREQ_QOS_MIN, FREQ_QOS_MIN_DEFAULT_VALUE);
	if (ret < 0)
		goto put;

	ret = freq_qos_add_request(&c->policy->constraints, &c->max_req,
				   FREQ_QOS_MAX, FREQ_QOS_MAX_DEFAULT_VALUE);
	if (ret < 0)
		goto rm_min;

	c->ready = true;
	return 0;

rm_min:
	freq_qos_remove_request(&c->min_req);
put:
	cpufreq_cpu_put(c->policy);
	c->policy = NULL;
	return ret;
}

static void cluster_exit(struct cluster *c)
{
	if (!c->ready)
		return;
	c->ready = false;
	/* Menghapus request mengembalikan batas ke default. */
	freq_qos_remove_request(&c->max_req);
	freq_qos_remove_request(&c->min_req);
	cpufreq_cpu_put(c->policy);
	c->policy = NULL;
}

/* ---------------- GPU boost (MediaTek GED) ----------------
 * Fungsi GED tidak ada di ABI GKI, jadi diatur lewat file sysfs miliknya.
 * custom_boost_gpu_freq memakai indeks OPP: 0 = frekuensi tertinggi,
 * 24 = terendah (25 level di perangkat ini). Nilai asli disimpan saat boost
 * dinyalakan, lalu dikembalikan saat gaming mode mati, saat throttle,
 * atau saat modul di-unload. Semua I/O jalan di process context.
 */
#define GED_BOOST_NODE	"/sys/kernel/ged/hal/custom_boost_gpu_freq"
#define GPU_OPP_MAX	24

static unsigned int gpu_boost_opp = 14;	/* batas bawah GPU saat gaming */
static bool gpu_boost_enable = true;
static int gpu_saved_opp;
static int gpu_applied_opp = -1;
static bool gpu_boosted;

static int ged_read_int(const char *path, int *val)
{
	struct file *f;
	char buf[64] = {};
	loff_t pos = 0;
	ssize_t n;
	char *nl;

	f = filp_open(path, O_RDONLY, 0);
	if (IS_ERR(f))
		return PTR_ERR(f);
	n = kernel_read(f, buf, sizeof(buf) - 1, &pos);
	filp_close(f, NULL);
	if (n <= 0)
		return n ? (int)n : -EIO;

	/* Nilai ada di baris pertama; baris berikutnya info tambahan. */
	nl = strchr(buf, '\n');
	if (nl)
		*nl = '\0';
	return kstrtoint(strim(buf), 10, val);
}

static int ged_write_int(const char *path, int val)
{
	struct file *f;
	char buf[16];
	loff_t pos = 0;
	ssize_t n;
	int len = scnprintf(buf, sizeof(buf), "%d\n", val);

	f = filp_open(path, O_WRONLY, 0);
	if (IS_ERR(f))
		return PTR_ERR(f);
	n = kernel_write(f, buf, len, &pos);
	filp_close(f, NULL);
	return n < 0 ? (int)n : 0;
}

/* Panggil dengan perf_lock dipegang. */
static void gpu_update_locked(void)
{
	bool want = READ_ONCE(gpu_boost_enable) &&
		    atomic_read(&gaming_mode) &&
		    atomic_read(&cur_state) != STATE_THROTTLE;
	int ret;

	if (want) {
		int target = READ_ONCE(gpu_boost_opp);

		if (gpu_boosted && gpu_applied_opp == target)
			return;	/* sudah sama, tidak perlu I/O lagi */

		if (!gpu_boosted) {
			ret = ged_read_int(GED_BOOST_NODE, &gpu_saved_opp);
			if (ret) {
				pr_warn_ratelimited(MOD ": gagal baca GED boost (%d)\n", ret);
				return;
			}
		}
		ret = ged_write_int(GED_BOOST_NODE, target);
		if (ret) {
			pr_warn_ratelimited(MOD ": gagal tulis GED boost (%d)\n", ret);
			return;
		}
		gpu_applied_opp = target;
		gpu_boosted = true;
	} else if (gpu_boosted) {
		ret = ged_write_int(GED_BOOST_NODE, gpu_saved_opp);
		if (ret)
			pr_warn_ratelimited(MOD ": gagal restore GED boost (%d)\n", ret);
		gpu_boosted = false;
		gpu_applied_opp = -1;
	}
}

static void gpu_restore(void)
{
	mutex_lock(&perf_lock);
	if (gpu_boosted) {
		ged_write_int(GED_BOOST_NODE, gpu_saved_opp);
		gpu_boosted = false;
		gpu_applied_opp = -1;
	}
	mutex_unlock(&perf_lock);
}

static inline unsigned int pct_of(unsigned int v, unsigned int pct)
{
	return v * pct / 100;
}

/* Hanya boleh dipanggil dari process context (workqueue / sysfs). */
static void update_freq(void)
{
	enum thermal_state st;
	bool gaming, boost;
	int i;

	mutex_lock(&perf_lock);

	st     = atomic_read(&cur_state);
	gaming = atomic_read(&gaming_mode);
	boost  = atomic_read(&input_boosted);

	for (i = 0; i < ARRAY_SIZE(clusters); i++) {
		struct cluster *c = &clusters[i];
		unsigned int lo = c->hw_min, hi = c->hw_max;

		if (!c->ready)
			continue;

		if (st == STATE_THROTTLE)
			hi = pct_of(c->hw_max, c->throttle_pct);
		else if (st == STATE_WARN && !gaming)
			hi = pct_of(c->hw_max, c->warn_pct);
		else if (gaming)
			lo = c->hw_max;
		else if (boost)
			lo = pct_of(c->hw_max, c->boost_pct);

		if (lo > hi)
			lo = hi;

		/* Turunkan/naikkan max dulu, baru min, agar tidak crossing. */
		freq_qos_update_request(&c->max_req, hi);
		freq_qos_update_request(&c->min_req, lo);
	}

	gpu_update_locked();

	mutex_unlock(&perf_lock);
}

static int read_temp(int *temp)
{
	static const char * const zones[] = {
		"mtktscpu", "mtktsAP", "cpu-thermal", "soc-thermal", NULL,
	};
	int i;

	if (!cached_tz) {
		for (i = 0; zones[i]; i++) {
			struct thermal_zone_device *tz =
				thermal_zone_get_zone_by_name(zones[i]);
			if (!IS_ERR_OR_NULL(tz)) {
				cached_tz = tz;
				break;
			}
		}
	}
	if (!cached_tz)
		return -ENODEV;

	return thermal_zone_get_temp(cached_tz, temp);
}

static void thermal_work_fn(struct work_struct *work)
{
	unsigned int thr = READ_ONCE(throttle_temp);
	unsigned int warn = thr - 7000;
	unsigned int cool = thr - 15000;
	enum thermal_state old = atomic_read(&cur_state), new = old;
	int temp;

	if (read_temp(&temp))
		goto reschedule;

	atomic_set(&current_temp, temp);

	switch (old) {
	case STATE_NORMAL:
		if (temp >= (int)thr)
			new = STATE_THROTTLE;
		else if (temp >= (int)warn)
			new = STATE_WARN;
		break;
	case STATE_WARN:
		if (temp >= (int)thr)
			new = STATE_THROTTLE;
		else if (temp < (int)(warn - TEMP_HYSTERESIS))
			new = STATE_NORMAL;
		break;
	case STATE_THROTTLE:
		if (temp < (int)(thr - TEMP_HYSTERESIS))
			new = STATE_WARN;
		if (temp < (int)cool)
			new = STATE_NORMAL;
		break;
	}

	if (new != old) {
		atomic_set(&cur_state, new);
		pr_info(MOD ": thermal state -> %d (temp=%d)\n", new, temp);
		update_freq();
	}

reschedule:
	queue_delayed_work(perf_wq, &thermal_work,
			   msecs_to_jiffies(THERMAL_POLL_MS));
}

static void boost_start_fn(struct work_struct *work)
{
	update_freq();
}

static void boost_expire_fn(struct work_struct *work)
{
	atomic_set(&input_boosted, 0);
	update_freq();
}

/* Konteks atomic: DILARANG sleep di sini. */
static void input_event_handler(struct input_handle *handle,
				unsigned int type, unsigned int code,
				int value)
{
	if (type != EV_ABS && type != EV_KEY)
		return;

	if (!atomic_xchg(&input_boosted, 1))
		queue_work(perf_wq, &boost_start_work);

	mod_delayed_work(perf_wq, &boost_expire_work,
			 msecs_to_jiffies(INPUT_BOOST_MS));
}

static int input_connect(struct input_handler *handler,
			 struct input_dev *dev,
			 const struct input_device_id *id)
{
	struct input_handle *handle;
	int ret;

	handle = kzalloc(sizeof(*handle), GFP_KERNEL);
	if (!handle)
		return -ENOMEM;

	handle->dev     = dev;
	handle->handler = handler;
	handle->name    = MOD;

	ret = input_register_handle(handle);
	if (ret)
		goto free;

	ret = input_open_device(handle);
	if (ret)
		goto unregister;

	return 0;

unregister:
	input_unregister_handle(handle);
free:
	kfree(handle);
	return ret;
}

static void input_disconnect(struct input_handle *handle)
{
	input_close_device(handle);
	input_unregister_handle(handle);
	kfree(handle);
}

static const struct input_device_id input_ids[] = {
	{ .flags = INPUT_DEVICE_ID_MATCH_EVBIT,
	  .evbit = { BIT_MASK(EV_ABS) } },
	{ .flags = INPUT_DEVICE_ID_MATCH_EVBIT,
	  .evbit = { BIT_MASK(EV_KEY) } },
	{ },
};

static struct input_handler cortex_input_handler = {
	.event      = input_event_handler,
	.connect    = input_connect,
	.disconnect = input_disconnect,
	.name       = MOD,
	.id_table   = input_ids,
};

/* ---------------- sysfs ---------------- */

static ssize_t gaming_mode_show(struct kobject *kobj,
				struct kobj_attribute *attr, char *buf)
{
	return sysfs_emit(buf, "%d\n", atomic_read(&gaming_mode));
}

static ssize_t gaming_mode_store(struct kobject *kobj,
				 struct kobj_attribute *attr,
				 const char *buf, size_t count)
{
	bool val;

	if (kstrtobool(buf, &val))
		return -EINVAL;

	atomic_set(&gaming_mode, val);
	update_freq();	/* process context, aman */
	pr_info(MOD ": gaming mode %s\n", val ? "ON" : "OFF");
	return count;
}

static ssize_t temp_show(struct kobject *kobj,
			 struct kobj_attribute *attr, char *buf)
{
	return sysfs_emit(buf, "%d\n", atomic_read(&current_temp));
}

static ssize_t state_show(struct kobject *kobj,
			  struct kobj_attribute *attr, char *buf)
{
	static const char * const names[] = { "normal", "warn", "throttle" };

	return sysfs_emit(buf, "%s\n", names[atomic_read(&cur_state)]);
}

static ssize_t throttle_temp_show(struct kobject *kobj,
				  struct kobj_attribute *attr, char *buf)
{
	return sysfs_emit(buf, "%u\n", READ_ONCE(throttle_temp));
}

static ssize_t throttle_temp_store(struct kobject *kobj,
				   struct kobj_attribute *attr,
				   const char *buf, size_t count)
{
	unsigned int val;

	if (kstrtouint(buf, 10, &val))
		return -EINVAL;
	if (val < 60000 || val > 100000)
		return -EINVAL;

	WRITE_ONCE(throttle_temp, val);
	pr_info(MOD ": throttle temp set to %u\n", val);
	return count;
}

static struct kobj_attribute attr_gaming =
	__ATTR(gaming_mode, 0644, gaming_mode_show, gaming_mode_store);
static struct kobj_attribute attr_temp =
	__ATTR(temperature, 0444, temp_show, NULL);
static struct kobj_attribute attr_state =
	__ATTR(thermal_state, 0444, state_show, NULL);
static struct kobj_attribute attr_ttemp =
	__ATTR(throttle_temp, 0644, throttle_temp_show, throttle_temp_store);

static ssize_t gpu_boost_opp_show(struct kobject *kobj,
				  struct kobj_attribute *attr, char *buf)
{
	return sysfs_emit(buf, "%u\n", READ_ONCE(gpu_boost_opp));
}

static ssize_t gpu_boost_opp_store(struct kobject *kobj,
				   struct kobj_attribute *attr,
				   const char *buf, size_t count)
{
	unsigned int val;

	if (kstrtouint(buf, 10, &val) || val > GPU_OPP_MAX)
		return -EINVAL;

	WRITE_ONCE(gpu_boost_opp, val);
	update_freq();
	return count;
}

static ssize_t gpu_boost_show(struct kobject *kobj,
			      struct kobj_attribute *attr, char *buf)
{
	return sysfs_emit(buf, "%d\n", READ_ONCE(gpu_boost_enable));
}

static ssize_t gpu_boost_store(struct kobject *kobj,
			       struct kobj_attribute *attr,
			       const char *buf, size_t count)
{
	bool val;

	if (kstrtobool(buf, &val))
		return -EINVAL;

	WRITE_ONCE(gpu_boost_enable, val);
	update_freq();
	return count;
}

static struct kobj_attribute attr_gpu_opp =
	__ATTR(gpu_boost_opp, 0644, gpu_boost_opp_show, gpu_boost_opp_store);
static struct kobj_attribute attr_gpu_en =
	__ATTR(gpu_boost, 0644, gpu_boost_show, gpu_boost_store);

static struct attribute *perf_attrs[] = {
	&attr_gaming.attr,
	&attr_temp.attr,
	&attr_state.attr,
	&attr_ttemp.attr,
	&attr_gpu_opp.attr,
	&attr_gpu_en.attr,
	NULL,
};

static const struct attribute_group perf_attr_group = {
	.attrs = perf_attrs,
};

static struct kobject *perf_kobj;

/* ---------------- init / exit ---------------- */

static int __init cortex_perf_init(void)
{
	int ret;

	pr_info(MOD ": initializing for Helio G81 Ultra\n");

	ret = cluster_init(LITTLE, little_cpu);
	if (ret) {
		pr_err(MOD ": little cluster (cpu%d) init failed: %d\n",
		       little_cpu, ret);
		return ret;
	}

	ret = cluster_init(BIG, big_cpu);
	if (ret) {
		pr_err(MOD ": big cluster (cpu%d) init failed: %d\n",
		       big_cpu, ret);
		goto err_little;
	}

	perf_wq = alloc_workqueue(MOD, WQ_HIGHPRI, 1);
	if (!perf_wq) {
		ret = -ENOMEM;
		goto err_big;
	}

	/* Semua work di-init SEBELUM sumber event apa pun aktif. */
	INIT_DELAYED_WORK(&thermal_work, thermal_work_fn);
	INIT_DELAYED_WORK(&boost_expire_work, boost_expire_fn);
	INIT_WORK(&boost_start_work, boost_start_fn);

	perf_kobj = kobject_create_and_add(MOD, kernel_kobj);
	if (!perf_kobj) {
		ret = -ENOMEM;
		goto err_wq;
	}

	ret = sysfs_create_group(perf_kobj, &perf_attr_group);
	if (ret)
		goto err_kobj;

	ret = input_register_handler(&cortex_input_handler);
	if (ret)
		goto err_sysfs;

	queue_delayed_work(perf_wq, &thermal_work, msecs_to_jiffies(2000));

	pr_info(MOD ": loaded, sysfs: /sys/kernel/" MOD "/\n");
	return 0;

err_sysfs:
	sysfs_remove_group(perf_kobj, &perf_attr_group);
err_kobj:
	kobject_put(perf_kobj);
err_wq:
	destroy_workqueue(perf_wq);
err_big:
	cluster_exit(BIG);
err_little:
	cluster_exit(LITTLE);
	return ret;
}

static void __exit cortex_perf_exit(void)
{
	/* 1. hentikan sumber event */
	input_unregister_handler(&cortex_input_handler);
	/* 2. hentikan semua work (cancel_*_sync aman untuk self-requeue) */
	cancel_delayed_work_sync(&thermal_work);
	cancel_delayed_work_sync(&boost_expire_work);
	cancel_work_sync(&boost_start_work);
	/* 3. tutup antarmuka userspace */
	sysfs_remove_group(perf_kobj, &perf_attr_group);
	kobject_put(perf_kobj);
	destroy_workqueue(perf_wq);
	/* 3b. kembalikan GPU boost ke nilai asli */
	gpu_restore();
	/* 4. lepas QoS -> frekuensi kembali ke kontrol governor */
	cluster_exit(BIG);
	cluster_exit(LITTLE);
	pr_info(MOD ": unloaded\n");
}

module_init(cortex_perf_init);
module_exit(cortex_perf_exit);
MODULE_LICENSE("GPL");
MODULE_AUTHOR("CortexVoid");
MODULE_DESCRIPTION("Performance & thermal for Helio G81 Ultra");
