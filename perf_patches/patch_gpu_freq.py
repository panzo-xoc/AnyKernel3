#!/usr/bin/env python3

import pathlib, sys

DEVFREQ = pathlib.Path("drivers/devfreq/devfreq.c")
DEVFREQ_GOV = pathlib.Path("drivers/devfreq/governor.h")
DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")

DEVFREQ_PATCHES = [
    (
        "\tdf->min_freq = 0;\n"
        "\tdf->max_freq = ULONG_MAX;\n",
        "\tdf->min_freq = df->profile->initial_freq / 2;\n"
        "\tdf->max_freq = ULONG_MAX;\n",
        "devfreq: gpu min_freq floor to 50% of initial_freq"
    ),
    (
        "\tdf->min_freq = 0;\n",
        "\tdf->min_freq = df->profile->initial_freq / 2;\n",
        "devfreq: gpu min_freq floor fallback"
    ),
]

DEFCONFIG_PATCHES = [
    (
        "CONFIG_PM_DEVFREQ=y\n",
        "CONFIG_PM_DEVFREQ=y\n"
        "CONFIG_DEVFREQ_GOV_PERFORMANCE=y\n",
        "defconfig: enable devfreq performance governor"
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
    patch_file(DEVFREQ, DEVFREQ_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
