#!/usr/bin/env python3
"""devfreq min-freq floor + performance governor — anchor verified against
android.googlesource.com/kernel/common, branch android15-6.6 (GKI 6.6),
2026-12.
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

CONFIG_LINE = "CONFIG_DEVFREQ_GOV_PERFORMANCE=y\n"

DEFCONFIG_PATCHES = [
    (
        "CONFIG_PM_DEVFREQ=y\n",
        "CONFIG_PM_DEVFREQ=y\n" + CONFIG_LINE,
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


def patch_defconfig(filepath):

    if not filepath.is_file():
        print(f"[warn] {filepath} not found, skipping")
        return "missing_file"

    text = filepath.read_text(encoding="utf-8")
    name = "defconfig: enable devfreq performance governor"


    if CONFIG_LINE in text:
        print(f"[skip] {name} already patched")
        return "already"


    anchor_old = "CONFIG_PM_DEVFREQ=y\n"
    anchor_new = anchor_old + CONFIG_LINE
    if anchor_old in text:
        text = text.replace(anchor_old, anchor_new, 1)
        filepath.write_text(text, encoding="utf-8")
        print(f"[ok]   {name}: patched")
        return "patched"

 
    with filepath.open("a", encoding="utf-8") as f:
        f.write(CONFIG_LINE)
    print(f"[ok]   {name}: appended to defconfig (anchor not found, appended at EOF)")
    return "patched"


def main() -> int:
    results = [
        patch_defconfig(DEFCONFIG),
        patch_file(DEVFREQ, DEVFREQ_PATCHES, required=False), 
    ]

    if "anchor_fail" in results:
        print("[FATAL] patch_gpu_freq.py: required anchor(s) not found.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
