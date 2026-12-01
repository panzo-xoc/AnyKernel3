#!/usr/bin/env python3

import pathlib, sys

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
        "\tsg_cpu->util = util;\n",
        "\tsg_cpu->util = max(util, sg_cpu->max * 6 / 10);\n",
        "schedutil: boost util floor to 60% of max capacity"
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

def main() -> int:
    patch_file(DEFCONFIG, DEFCONFIG_PATCHES)
    patch_file(SCHEDUTIL, SCHEDUTIL_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
