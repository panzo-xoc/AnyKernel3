#!/usr/bin/env python3
"""Reduce input event processing latency for kernel 6.6.
- HRTICK_DL: high-res timer untuk RT/deadline task (input IRQ thread)
- Input handler thread priority tweak
"""

import pathlib, sys

FEATURES = pathlib.Path("kernel/sched/features.h")
INPUT = pathlib.Path("drivers/input/input.c")

FEATURES_PATCHES = [
    (
        "SCHED_FEAT(HRTICK_DL, false)\n",
        "SCHED_FEAT(HRTICK_DL, true)\n",
        "HRTICK_DL: high-res timer untuk input IRQ thread (false→true)"
    ),
]


INPUT_PATCHES = [
    (
        "\t\t\t\t  \"input\", dev);\n",
        "\t\t\t\t  \"input\", dev);\n"
        "\t\tsched_set_fifo_low(task);\n",
        "input kthread: set FIFO low priority"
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
    patch_file(FEATURES, FEATURES_PATCHES)
    patch_file(INPUT, INPUT_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
