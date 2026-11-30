#!/usr/bin/env python3
"""Lower VM swappiness and tune vfs_cache_pressure for
better multitasking and reduced app reload.
Supports GKI 5.10 / 5.15 / 6.1 / 6.6.
"""

import pathlib, sys

TARGET = pathlib.Path("mm/vmscan.c")

PATCHES = [
    (
        "int vm_swappiness = 100;\n",
        "int vm_swappiness = 60;\n",
        "vm_swappiness (100→60)"
    ),

    (
        "int vm_swappiness = 60;\n",
        "int vm_swappiness = 40;\n",
        "vm_swappiness (60→40)"
    ),
]

VFS_TARGET = pathlib.Path("fs/dcache.c")
VFS_PATCHES = [
    (
        "int sysctl_vfs_cache_pressure __read_mostly = 100;\n",
        "int sysctl_vfs_cache_pressure __read_mostly = 80;\n",
        "vfs_cache_pressure"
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
            print(f"[warn] anchor not found, skipping: {name}")
            continue
        text = text.replace(old, new, 1)
        print(f"[ok]   {name}: patched")
        changed = True
    if changed:
        filepath.write_text(text, encoding="utf-8")

def main() -> int:
    patch_file(TARGET, PATCHES)
    patch_file(VFS_TARGET, VFS_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
