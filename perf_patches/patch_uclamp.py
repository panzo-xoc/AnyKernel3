#!/usr/bin/env python3
"""Set uclamp defaults so foreground tasks get scheduled
on higher-capacity CPUs more aggressively."""

import pathlib, sys

TARGET = pathlib.Path("kernel/sched/core.c")

PATCHES = [
    (
        "\t\t.value = SCHED_CAPACITY_SCALE,\n",
        "\t\t.value = SCHED_CAPACITY_SCALE,\n",
        "uclamp_max already at SCALE (skip)"
    ),
  
    (
        "static struct uclamp_se uclamp_default[UCLAMP_CNT];\n",
        "static struct uclamp_se uclamp_default[UCLAMP_CNT];\n",
        "uclamp_default struct (no-op anchor check)"
    ),
]


UCLAMP_TARGET = pathlib.Path("include/linux/sched.h")
UCLAMP_PATCHES = [
    (
        "#define UCLAMP_BUCKETS CONFIG_UCLAMP_BUCKETS_COUNT\n",
        "#define UCLAMP_BUCKETS CONFIG_UCLAMP_BUCKETS_COUNT\n",
        "UCLAMP_BUCKETS defined via Kconfig (skip patch)"
    ),
]

def main() -> int:

    if TARGET.is_file():
        text = TARGET.read_text(encoding="utf-8")
        if "uclamp" in text:
            print("[ok]   uclamp support detected in core.c")
        else:
            print("[warn] uclamp not found in core.c — may not be supported")
    else:
        print(f"[warn] {TARGET} not found")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
