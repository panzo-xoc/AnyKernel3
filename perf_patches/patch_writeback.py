#!/usr/bin/env python3

import pathlib, sys

TARGET = pathlib.Path("mm/page-writeback.c")

PATCHES = [
    (
        "int dirty_background_ratio = 10;\n",
        "int dirty_background_ratio = 5;\n",
        "dirty_background_ratio (10→5)"
    ),
    (
        "int vm_dirty_ratio = 20;\n",
        "int vm_dirty_ratio = 10;\n",
        "vm_dirty_ratio (20→10)"
    ),
    (
        "unsigned int dirty_writeback_interval = 5 * 100; /* centiseconds */\n",
        "unsigned int dirty_writeback_interval = 3 * 100; /* centiseconds */\n",
        "dirty_writeback_interval (500→300cs)"
    ),
    (
        "unsigned int dirty_expire_interval = 30 * 100; /* centiseconds */\n",
        "unsigned int dirty_expire_interval = 20 * 100; /* centiseconds */\n",
        "dirty_expire_interval (3000→2000cs)"
    ),
]

def main() -> int:
    if not TARGET.is_file():
        print(f"[warn] {TARGET} not found, skipping")
        return 0
    text = TARGET.read_text(encoding="utf-8")
    changed = False
    for old, new, name in PATCHES:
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
        TARGET.write_text(text, encoding="utf-8")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
