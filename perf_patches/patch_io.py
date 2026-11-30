#!/usr/bin/env python3
"""Set mq-deadline as default I/O scheduler for lower
storage latency. Supports GKI 5.10 / 5.15 / 6.1 / 6.6.
"""

import pathlib, sys


TARGET = pathlib.Path("block/elevator.c")

PATCHES = [
    (
        'static char chosen_elevator[ELV_NAME_MAX] = "none";\n',
        'static char chosen_elevator[ELV_NAME_MAX] = "mq-deadline";\n',
        "default_elevator (none→mq-deadline)"
    ),
    (
        'static char chosen_elevator[ELV_NAME_MAX] = "";\n',
        'static char chosen_elevator[ELV_NAME_MAX] = "mq-deadline";\n',
        "default_elevator (empty→mq-deadline)"
    ),
]


BLK_TARGET = pathlib.Path("block/blk-settings.c")
BLK_PATCHES = [
    (
        "\tq->backing_dev_info->ra_pages =\n\t\t(VM_MAX_READAHEAD * 1024) / PAGE_SIZE;\n",
        "\tq->backing_dev_info->ra_pages = 512;\n",
        "read_ahead_kb (VM_MAX→512)"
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
    if changed:
        filepath.write_text(text, encoding="utf-8")

def main() -> int:
    patch_file(TARGET, PATCHES)
    patch_file(BLK_TARGET, BLK_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
