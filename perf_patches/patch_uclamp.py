#!/usr/bin/env python3
import pathlib

CORE = pathlib.Path("kernel/sched/core.c")
DEFCONFIG = pathlib.Path("arch/arm64/configs/gki_defconfig")

CORE_PATCHES = [
    (
        "DEFINE_STATIC_KEY_FALSE(sched_uclamp_used);\n",
        "DEFINE_STATIC_KEY_FALSE(sched_uclamp_used);\n"
        "EXPORT_SYMBOL_GPL(sched_uclamp_used);\n",
        "core.c: export sched_uclamp_used for GKI ABI"
    ),
    (
        "\tuc_eff = uclamp_eff_get(p, clamp_id);\n"
        "\treturn (unsigned long)uc_eff.value;\n"
        "}\n",
        "\tuc_eff = uclamp_eff_get(p, clamp_id);\n"
        "\treturn (unsigned long)uc_eff.value;\n"
        "}\n"
        "EXPORT_SYMBOL_GPL(uclamp_eff_value);\n",
        "core.c: export uclamp_eff_value for GKI ABI"
    ),
]

DEFCONFIG_PATCHES = [
    (
        "CONFIG_UCLAMP_TASK=y\n",
        "CONFIG_UCLAMP_TASK=y\n",
        "CONFIG_UCLAMP_TASK already enabled (skip)"
    ),
    (
        "CONFIG_CGROUP_SCHED=y\n",
        "CONFIG_CGROUP_SCHED=y\n"
        "CONFIG_UCLAMP_TASK=y\n"
        "CONFIG_UCLAMP_TASK_GROUP=y\n",
        "defconfig: enable CONFIG_UCLAMP_TASK + CONFIG_UCLAMP_TASK_GROUP"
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


def sanity_check_core():
    if not CORE.is_file():
        print(f"[warn] {CORE} not found")
        return
    text = CORE.read_text(encoding="utf-8")
    if "uclamp" in text:
        print("[ok]   uclamp support detected in core.c")
    else:
        print("[warn] uclamp not found in core.c")


def main() -> int:
    sanity_check_core()
    patch_file(CORE, CORE_PATCHES)
    patch_file(DEFCONFIG, DEFCONFIG_PATCHES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
