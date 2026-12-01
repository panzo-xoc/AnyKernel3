#!/usr/bin/env python3
"""devfreq min-freq floor + performance governor — anchor verified against
android.googlesource.com/kernel/common, branch android15-6.6 (GKI 6.6),
2026-12.

FIX vs the previous version:
The old anchor (`df->min_freq = 0;` / `df->max_freq = ULONG_MAX;`) does not
exist anywhere in real devfreq.c, at any kernel version checked (5.10
through current mainline). The actual struct field names are
`scaling_min_freq` / `scaling_max_freq`, and they're set from the OPP
table in devfreq_add_device(), like this (kernel/common, android15-6.6):

    devfreq->scaling_min_freq = find_available_min_freq(devfreq);
    if (!devfreq->scaling_min_freq) {
            mutex_unlock(&devfreq->lock);
            err = -EINVAL;
            goto err_dev;
    }

This version patches that real block instead, adding a floor at 50% of
the device's initial_freq, same intent as before.

IMPORTANT — two things this patch can NOT guarantee for you:
1. drivers/devfreq/devfreq.c is GENERIC: every devfreq consumer on the
   system goes through devfreq_add_device() (GPU, DDR/memory bus,
   anything else using devfreq), not just GPU. This patch floors ALL of
   them, which may hurt battery/thermal on non-GPU devfreq users more
   than intended. If you only want the GPU floored, do it in the GPU's
   own devfreq profile/governor instead, if your tree has one.
2. On many MTK (and other vendor) SoCs, the GPU's real devfreq
   governor lives in a vendor-specific driver (closed or separately
   built DLKM), not in this common kernel/common tree at all. If that's
   your case, patching this file may build and "apply" successfully but
   never actually touch your GPU's real frequency floor. Verify by
   checking whether your kernel/common tree even owns the GPU's devfreq
   profile, or whether it's registered from a vendor module elsewhere.
"""

import pathlib

DEVFREQ = pathlib.Path("drivers/devfreq/devfreq.c")
DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")

DEVFREQ_PATCHES = [
    (
        "\tdevfreq->scaling_min_freq = find_available_min_freq(devfreq);\n"
        "\tif (!devfreq->scaling_min_freq) {\n"
        "\t\tmutex_unlock(&devfreq->lock);\n"
        "\t\terr = -EINVAL;\n"
        "\t\tgoto err_dev;\n"
        "\t}\n",
        "\tdevfreq->scaling_min_freq = find_available_min_freq(devfreq);\n"
        "\tif (!devfreq->scaling_min_freq) {\n"
        "\t\tmutex_unlock(&devfreq->lock);\n"
        "\t\terr = -EINVAL;\n"
        "\t\tgoto err_dev;\n"
        "\t}\n"
        "\tdevfreq->scaling_min_freq = max(devfreq->scaling_min_freq,\n"
        "\t\t\t\t\t devfreq->profile->initial_freq / 2);\n",
        "devfreq: min_freq floor to 50% of initial_freq (devfreq_add_device)"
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
    print("[hint] grep your actual tree for 'scaling_min_freq' in devfreq_add_device() "
          "and adjust the anchor to match.")
    return "anchor_fail" if required else "missing_file"


def main() -> int:
    results = [
        patch_file(DEFCONFIG, DEFCONFIG_PATCHES),
        patch_file(DEVFREQ, DEVFREQ_PATCHES, required=False),
    ]

    if "anchor_fail" in results:
        print("[FATAL] patch_gpu_freq.py: required anchor(s) not found.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

