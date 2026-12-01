#!/usr/bin/env python3
"""Reduce input event processing latency.
- HRTICK_DL: high-res timer for RT/deadline tasks (input IRQ thread)
- Input handler thread priority tweak (guarded, see note below)

NOTE on the fix:
The original version unconditionally inserted
    sched_set_fifo_low(task);
right after the first `"input", dev);` it found in input.c. That string
matches a generic request_threaded_irq(..., "input", dev) call site —
a `task`/`struct task_struct *` pointer is NOT guaranteed to be in scope
there, and sched_set_fifo_low() needs <linux/sched.h> included. Applying
it blindly risks a build failure ("task" undeclared) on kernels where
the anchor matches a plain IRQ-request site instead of a kthread.

This version only inserts the priority bump if it can actually find a
`task` (or similarly named) task_struct pointer declared in the same
function block above the anchor. Otherwise it skips that part and
leaves a clear warning so you can patch it by hand against your real
kernel/sched/fair.c and drivers/input/input.c sources.
"""

import pathlib
import re

FEATURES = pathlib.Path("kernel/sched/features.h")
INPUT = pathlib.Path("drivers/input/input.c")

FEATURES_PATCHES = [
    (
        "SCHED_FEAT(HRTICK_DL, false)\n",
        "SCHED_FEAT(HRTICK_DL, true)\n",
        "HRTICK_DL: high-res timer for input IRQ thread (false→true)"
    ),
]

ANCHOR = '\t\t\t\t  "input", dev);\n'
TASK_PTR_RE = re.compile(r"struct\s+task_struct\s*\*\s*task\b")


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


def patch_input_priority():
    if not INPUT.is_file():
        print(f"[warn] {INPUT} not found, skipping")
        return
    text = INPUT.read_text(encoding="utf-8")

    insert = ANCHOR + "\t\tsched_set_fifo_low(task);\n"
    if insert in text:
        print("[skip] input kthread priority already patched")
        return
    if ANCHOR not in text:
        print("[warn] anchor not found: input kthread priority")
        return

    idx = text.index(ANCHOR)
    # Look at a window of code just above the anchor for a real
    # `struct task_struct *task` declaration in scope.
    window = text[max(0, idx - 1500):idx]
    if not TASK_PTR_RE.search(window):
        print("[warn] no 'struct task_struct *task' found near anchor — "
              "skipping priority bump, insert manually against your actual "
              "kernel source to avoid a build break")
        return
    if "sched.h" not in text[:idx]:
        print("[warn] <linux/sched.h> not visibly included before anchor — "
              "sched_set_fifo_low() may need an explicit #include; check before building")

    text = text.replace(ANCHOR, insert, 1)
    print("[ok]   input kthread: set FIFO low priority")
    INPUT.write_text(text, encoding="utf-8")


def main() -> int:
    patch_file(FEATURES, FEATURES_PATCHES)
    patch_input_priority()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
    
