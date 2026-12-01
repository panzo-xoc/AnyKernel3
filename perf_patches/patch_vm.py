#!/usr/bin/env python3

import pathlib, sys

VMSCAN = pathlib.Path("mm/vmscan.c")
DCACHE = pathlib.Path("fs/dcache.c")

VMSCAN_PATCHES = [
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

DCACHE_PATCHES = [
    (
        "int sysctl_vfs_cache_pressure __read_mostly = 100;\n",
        "int sysctl_vfs_cache_pressure __read_mostly = 80;\n",
        "vfs_cache_pressure (100→80)"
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
    patch_file(VMSCAN, VMSCAN_PATCHES)
    patch_file(DCACHE, DCACHE_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
