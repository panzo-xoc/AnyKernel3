#!/usr/bin/env python3

import pathlib, sys

DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")
ELEVATOR = pathlib.Path("block/elevator.c")

DEFCONFIG_PATCHES = [
    (
        "CONFIG_MQ_IOSCHED_DEADLINE=y\n",
        "CONFIG_MQ_IOSCHED_DEADLINE=y\nCONFIG_DEFAULT_IOSCHED=\"mq-deadline\"\n",
        "defconfig: DEFAULT_IOSCHED mq-deadline"
    ),
]

ELEVATOR_PATCHES = [
    (
        'static char chosen_elevator[ELV_NAME_MAX] = "none";\n',
        'static char chosen_elevator[ELV_NAME_MAX] = "mq-deadline";\n',
        "elevator.c: none→mq-deadline"
    ),
    (
        'static char chosen_elevator[ELV_NAME_MAX] = "";\n',
        'static char chosen_elevator[ELV_NAME_MAX] = "mq-deadline";\n',
        "elevator.c: empty→mq-deadline"
    ),
]

def patch_file(filepath, patches):
    if not filepath.is_file():
        print(f"[warn] {filepath} not found, skipping")
        return
    text = filepath.read_text(encoding="utf-8")
    changed = False
    for old, new, name in patches:
        if "CONFIG_DEFAULT_IOSCHED" in text and "defconfig" in name:
            print(f"[skip] DEFAULT_IOSCHED already set")
            return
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
    patch_file(DEFCONFIG, DEFCONFIG_PATCHES)
    patch_file(ELEVATOR, ELEVATOR_PATCHES)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
