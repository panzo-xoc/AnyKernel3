#!/usr/bin/env python3
"""Enable kernel-side uclamp support so foreground tasks can be clamped
to higher-capacity CPUs more aggressively via userspace (cgroup/HAL).

NOTE on the fix:
The original script defined PATCHES / UCLAMP_PATCHES with old == new
(no-op strings) and main() never called patch_file() on them at all —
so running it changed nothing in core.c or sched.h, only printed a
diagnostic. This version keeps that diagnostic (still useful as a
sanity check) AND actually applies a real, idempotent change: it turns
on CONFIG_UCLAMP_TASK / CONFIG_UCLAMP_TASK_GROUP in the defconfig,
which is the actual prerequisite for uclamp-based foreground boosting
to have any effect at all. Without these configs, any userspace
uclamp.min tuning (cpuset/top-app group) is silently ignored by the
kernel.
"""

import pathlib

CORE = pathlib.Path("kernel/sched/core.c")
DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")

DEFCONFIG_PATCHES = [
    (
        "CONFIG_UCLAMP_TASK=y\n",
        "CONFIG_UCLAMP_TASK=y\n",
        "CONFIG_UCLAMP_TASK already enabled (skip)"
    ),
    (
        "CONFIG_CGROUP_SCHED=y\n",
        "CONFIG_CGROUP_SCHED=y\n"
        "CONFIG_UCLAMP_TASK=y\n"
        "CONFIG_UCLAMP_TASK_GROUP=y\n",
        "defconfig: enable CONFIG_UCLAMP_TASK + CONFIG_UCLAMP_TASK_GROUP"
    ),
]


def patch_file(filepath, patches):
    if not filepath.is_file():
        print(f"[warn] {filepath} not found, skipping")
        return
    text = filepath.read_text(encoding="utf-8")
    changed = False
    for old, new, name in patches:
        if new in text:
            print(f"[skip] {name} already patched")
            continue
        if old not in text:
            print(f"[warn] anchor not found: {name}")
            continue
        text = text.replace(old, new, 1)
        print(f"[ok]   {name}: patched")
        changed = True
        break
    if changed:
        filepath.write_text(text, encoding="utf-8")


def sanity_check_core():
    if not CORE.is_file():
        print(f"[warn] {CORE} not found")
        return
    text = CORE.read_text(encoding="utf-8")
    if "uclamp" in text:
        print("[ok]   uclamp support detected in core.c")
    else:
        print("[warn] uclamp not found in core.c — this kernel may predate uclamp, "
              "defconfig change below will be a no-op at runtime")


def main() -> int:
    sanity_check_core()
    patch_file(DEFCONFIG, DEFCONFIG_PATCHES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
    
