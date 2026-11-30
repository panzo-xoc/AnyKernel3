#!/usr/bin/env python3
"""Tune CFS scheduler defaults for better task responsiveness.
Reduces scheduling latency and wakeup granularity.
Supports GKI 5.10 / 5.15 / 6.1 / 6.6.
"""

import pathlib, sys

TARGET = pathlib.Path("kernel/sched/fair.c")

PATCHES = [
    (
        "unsigned int sysctl_sched_latency\t\t\t= 6000000ULL;\n",
        "unsigned int sysctl_sched_latency\t\t\t= 4000000ULL;\n",
        "sched_latency"
    ),
    (
        "unsigned int sysctl_sched_min_granularity\t\t= 750000ULL;\n",
        "unsigned int sysctl_sched_min_granularity\t\t= 500000ULL;\n",
        "sched_min_granularity"
    ),
    (
        "unsigned int sysctl_sched_wakeup_granularity\t\t= 1000000ULL;\n",
        "unsigned int sysctl_sched_wakeup_granularity\t\t= 800000ULL;\n",
        "sched_wakeup_granularity"
    ),
    (
        "unsigned int sysctl_sched_migration_cost\t= 500000ULL;\n",
        "unsigned int sysctl_sched_migration_cost\t= 250000ULL;\n",
        "sched_migration_cost"
    ),
]

def main() -> int:
    if not TARGET.is_file():
        print(f"::error::{TARGET} not found", file=sys.stderr)
        return 1

    text = TARGET.read_text(encoding="utf-8")
    changed = False

    for old, new, name in PATCHES:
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
        TARGET.write_text(text, encoding="utf-8")
        print("sched defaults updated.")
    else:
        print("nothing changed.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
