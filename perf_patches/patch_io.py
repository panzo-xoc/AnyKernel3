#!/usr/bin/env python3

import pathlib, sys

DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")
# NOTE: kernel 6.6+ (android15-6.6) removed the old single-queue
# `chosen_elevator` default-selection mechanism from block/elevator.c
# entirely — elevator_init_mq() now picks the default automatically
# (mq-deadline when shared tags are needed, otherwise "none"). There is
# no longer a single line to override, so that sub-patch is dropped.
# Only the defconfig Kconfig toggle below still applies.

IOSCHED_BLOCK = (
    "CONFIG_IOSCHED_BFQ=y\n"
    "CONFIG_MQ_IOSCHED_DEADLINE=y\n"
    "CONFIG_DEFAULT_IOSCHED=\"mq-deadline\"\n"
)


def patch_defconfig(filepath):
    if not filepath.is_file():
        print(f"[warn] {filepath} not found, skipping")
        return
    text = filepath.read_text(encoding="utf-8")
    if "CONFIG_DEFAULT_IOSCHED" in text:
        print("[skip] DEFAULT_IOSCHED already set")
        return
    if not text.endswith("\n"):
        text += "\n"
    text += IOSCHED_BLOCK
    filepath.write_text(text, encoding="utf-8")
    print("[ok]   defconfig: add mq-deadline as default iosched (appended at EOF)")


def main() -> int:
    patch_defconfig(DEFCONFIG)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
    
