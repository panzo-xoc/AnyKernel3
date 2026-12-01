#!/usr/bin/env python3

import pathlib, sys

TARGET = pathlib.Path("kernel/sched/fair.c")

PATCHES = [
    (
        "unsigned int sysctl_sched_base_slice\t\t\t= 750000ULL;\n",
        "unsigned int sysctl_sched_base_slice\t\t\t= 500000ULL;\n",
        "sched_base_slice (750000→500000)"
    ),
    (
        "__read_mostly unsigned int sysctl_sched_migration_cost\t= 500000UL;\n",
        "__read_mostly unsigned int sysctl_sched_migration_cost\t= 250000UL;\n",
        "sched_migration_cost (500000→250000)"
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
