#!/usr/bin/env python3

import pathlib, sys

TARGET = pathlib.Path("kernel/sched/cpufreq_schedutil.c")

PATCHES = [
    (
        "#define LATENCY_MULTIPLIER\t\t\t(1000)\n",
        "#define LATENCY_MULTIPLIER\t\t\t(500)\n",
        "LATENCY_MULTIPLIER (1000→500us)"
    ),
    (
        "#define LATENCY_MULTIPLIER (1000)\n",
        "#define LATENCY_MULTIPLIER (500)\n",
        "LATENCY_MULTIPLIER fallback (1000→500us)"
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
        break
    if changed:
        TARGET.write_text(text, encoding="utf-8")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
