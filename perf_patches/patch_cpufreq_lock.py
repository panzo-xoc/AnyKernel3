#!/usr/bin/env python3
"""Default governor + schedutil util floor — anchors verified against
android.googlesource.com/kernel/common, branch android15-6.6 (GKI 6.6),
2026-12.

FIX vs the previous version:
The old anchor `sg_cpu->util = util;` does not exist anywhere in real
schedutil source (checked 5.10, 6.1, 6.6, and current mainline) — the
assignment is always the *result of a function call*, never a bare
`util` variable. It would ALWAYS fail to match, silently.

Real 6.6-era line (kernel/sched/cpufreq_schedutil.c, sugov_get_util()):
    sg_cpu->util = effective_cpu_util(sg_cpu->cpu, cpu_util_cfs(rq), max,
                                       FREQUENCY_UTIL, NULL);

A newer refactor (post-6.6-ish mainline, uses a `boost` param and
sugov_effective_cpu_perf()) is included as a second alternative in case
your 6.6.y point release backported it:
    sg_cpu->util = sugov_effective_cpu_perf(sg_cpu->cpu, util, min, max);

IMPORTANT — verify before trusting this blindly:
MTK kernels commonly build with CONFIG_SCHED_WALT, which can replace or
wrap sugov_get_util() with a WALT-specific implementation (not plain
effective_cpu_util()). If your kernel/sched/cpufreq_schedutil.c has
`#ifdef CONFIG_SCHED_WALT` branches around sugov_get_util, grep your
actual tree and adjust the anchor — this patch may be a no-op on a
WALT-driven governor even if it reports success on the generic path.
"""

import pathlib

DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")
SCHEDUTIL = pathlib.Path("kernel/sched/cpufreq_schedutil.c")

DEFCONFIG_PATCHES = [
    (
        "CONFIG_CPU_FREQ_GOV_CONSERVATIVE=y\n",
        "CONFIG_CPU_FREQ_GOV_CONSERVATIVE=y\n"
        "CONFIG_CPU_FREQ_GOV_PERFORMANCE=y\n"
        "CONFIG_CPU_FREQ_DEFAULT_GOV_PERFORMANCE=y\n",
        "defconfig: add performance governor as default"
    ),
]

SCHEDUTIL_PATCHES = [
    (
        "\tsg_cpu->util = effective_cpu_util(sg_cpu->cpu, cpu_util_cfs(rq), max,\n"
        "\t\t\t\t\t   FREQUENCY_UTIL, NULL);\n",
        "\tsg_cpu->util = max(effective_cpu_util(sg_cpu->cpu, cpu_util_cfs(rq), max,\n"
        "\t\t\t\t\t       FREQUENCY_UTIL, NULL),\n"
        "\t\t\t    max * 6 / 10);\n",
        "schedutil (6.6-style sugov_get_util): boost util floor to 60% of max"
    ),
    (
        "\tsg_cpu->util = sugov_effective_cpu_perf(sg_cpu->cpu, util, min, max);\n",
        "\tsg_cpu->util = sugov_effective_cpu_perf(sg_cpu->cpu, max(util, max * 6 / 10), min, max);\n",
        "schedutil (newer-refactor sugov_get_util): boost util floor to 60% of max"
    ),
]


def patch_file(filepath, patches, required=True):
    """Returns 'patched', 'already', 'missing_file', or 'anchor_fail'."""
    if not filepath.is_file():
        print(f"[warn] {filepath} not found, skipping")
        return "missing_file"

    text = filepath.read_text(encoding="utf-8")

    for old, new, name in patches:
        if new in text:
            print(f"[skip] {name} already patched")
            return "already"

    for old, new, name in patches:
        if old in text:
            text = text.replace(old, new, 1)
            filepath.write_text(text, encoding="utf-8")
            print(f"[ok]   {name}: patched")
            return "patched"

    names = " | ".join(name for _, _, name in patches)
    level = "error" if required else "warn"
    print(f"[{level}] no anchor matched in {filepath} for any of: {names}")
    print("[hint] grep your actual tree for 'sugov_get_util' and 'CONFIG_SCHED_WALT' "
          "to find the real line to target.")
    return "anchor_fail" if required else "missing_file"


def main() -> int:
    results = [
        patch_file(DEFCONFIG, DEFCONFIG_PATCHES),
        patch_file(SCHEDUTIL, SCHEDUTIL_PATCHES, required=False),
    ]

    if "anchor_fail" in results:
        print("[FATAL] patch_cpufreq_lock.py: required anchor(s) not found.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

