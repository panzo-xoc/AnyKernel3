#!/usr/bin/env python3

import pathlib, sys

FEATURES = pathlib.Path("kernel/sched/features.h")
FAIR = pathlib.Path("kernel/sched/fair.c")

FEATURES_PATCHES = [
    (
        "SCHED_FEAT(HRTICK, false)\n",
        "SCHED_FEAT(HRTICK, true)\n",
        "HRTICK (false→true)"
    ),
    (
        "SCHED_FEAT(NEXT_BUDDY, false)\n",
        "SCHED_FEAT(NEXT_BUDDY, true)\n",
        "NEXT_BUDDY (false→true)"
    ),
]

FAIR_PATCHES = [
    (
        "unsigned int sysctl_sched_base_slice\t\t\t= 500000ULL;\n",
        "unsigned int sysctl_sched_base_slice\t\t\t= 400000ULL;\n",
        "sched_base_slice (500000→400000)"
    ),
    (
        "unsigned int sysctl_sched_base_slice\t\t\t= 750000ULL;\n",
        "unsigned int sysctl_sched_base_slice\t\t\t= 400000ULL;\n",
        "sched_base_slice (750000→400000) fallback"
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
    patch_file(FAIR, FAIR_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
