#!/usr/bin/env python3
"""Lower schedutil rate_limit_us so CPU frequency ramps up faster
under sudden load bursts."""

import pathlib, sys

TARGET = pathlib.Path("drivers/cpufreq/schedutil.c")

PATCHES = [
    # 5.10 / 5.15
    (
        "\t\trate_limit_us = 1000;\n",
        "\t\trate_limit_us = 500;\n",
        "rate_limit_us single-CPU (1000→500us)"
    ),
    (
        "\t\trate_limit_us = 500;\n",
        "\t\trate_limit_us = 200;\n",
        "rate_limit_us multi-CPU (500→200us)"
    ),
    # 6.1 / 6.6
    (
        "\tsg_policy->tunables->rate_limit_us = LATENCY_MULTIPLIER;\n",
        "\tsg_policy->tunables->rate_limit_us = LATENCY_MULTIPLIER / 2;\n",
        "rate_limit_us via LATENCY_MULTIPLIER (→/2)"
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
