#!/usr/bin/env python3
import argparse
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r"^<.*>$")


def strip_cmake_comments(text):
    return "\n".join(line.split("#", 1)[0] for line in text.splitlines())


def parse_macro_list(cmakelists, name):
    clean = strip_cmake_comments(cmakelists)
    match = re.search(
        r"set\s*\(\s*" + re.escape(name) + r"\s+(.*?)\)",
        clean,
        re.DOTALL | re.IGNORECASE,
    )
    if not match:
        return None
    return [token for token in match.group(1).split() if token]


def merged_cache(presets, preset):
    by_name = {p["name"]: p for p in presets.get("configurePresets", [])}
    merged = {}

    def apply(current, stack):
        if current["name"] in stack:
            return
        parents = current.get("inherits")
        if isinstance(parents, str):
            parents = [parents]
        for parent_name in parents or []:
            parent = by_name.get(parent_name)
            if parent:
                apply(parent, stack | {current["name"]})
        merged.update(current.get("cacheVariables", {}))

    apply(preset, set())
    return merged


def load_json(path, errors):
    try:
        return json.loads(path.read_text())
    except OSError as exc:
        errors.append(f"{path.name}: cannot read ({exc})")
    except json.JSONDecodeError as exc:
        errors.append(f"{path.name}: invalid JSON ({exc})")
    return None


def visible_presets(presets):
    configure = presets.get("configurePresets", [])
    visible = [p for p in configure if not p.get("hidden")]
    return visible or configure


def check_gitignore(root, errors):
    path = root / ".gitignore"
    if not path.exists():
        errors.append(".gitignore not found; add CMakePresets.json")
        return
    lines = [line.strip() for line in path.read_text().splitlines()]
    patterns = {"CMakePresets.json", "/CMakePresets.json", "**/CMakePresets.json"}
    if not any(line in patterns for line in lines):
        errors.append("CMakePresets.json is not listed in .gitignore")


def check_project(root):
    errors = []
    warnings = []

    cmakelists_path = root / "CMakeLists.txt"
    if not cmakelists_path.exists():
        return ["root CMakeLists.txt not found"], warnings

    cmakelists = cmakelists_path.read_text()
    string_macros = parse_macro_list(cmakelists, "PRJ_STRING_MACROS")
    value_macros = parse_macro_list(cmakelists, "PRJ_VALUE_MACROS")

    if string_macros is None and value_macros is None:
        errors.append(
            "root CMakeLists.txt declares neither PRJ_STRING_MACROS nor PRJ_VALUE_MACROS"
        )
        return errors, warnings

    string_macros = string_macros or []
    value_macros = value_macros or []

    overlap = sorted(set(string_macros) & set(value_macros))
    if overlap:
        errors.append("macro listed in both inventories: " + ", ".join(overlap))

    inventory = set(string_macros) | set(value_macros)
    if not inventory:
        errors.append("both macro inventories are empty")

    local_path = root / "CMakePresets.json"
    example_path = root / "CMakePresets_example.json"

    local = None
    example = None
    if not local_path.exists():
        errors.append("CMakePresets.json not found (copy CMakePresets_example.json)")
    else:
        local = load_json(local_path, errors)
    if not example_path.exists():
        errors.append("CMakePresets_example.json not found")
    else:
        example = load_json(example_path, errors)

    check_gitignore(root, errors)

    if local is not None:
        local_presets = visible_presets(local)
        if not local_presets:
            errors.append("CMakePresets.json has no configure presets")
        for preset in local_presets:
            cache = merged_cache(local, preset)
            for macro in sorted(inventory):
                if macro not in cache:
                    errors.append(
                        f"CMakePresets.json preset '{preset['name']}': missing macro {macro}"
                    )
                    continue
                value = str(cache[macro])
                if value.strip() == "":
                    errors.append(
                        f"CMakePresets.json preset '{preset['name']}': {macro} is empty"
                    )
                elif PLACEHOLDER.match(value.strip()):
                    errors.append(
                        f"CMakePresets.json preset '{preset['name']}': {macro} still contains placeholder {value}"
                    )
        hidden_cache = set()
        for preset in local.get("configurePresets", []):
            if preset.get("hidden"):
                hidden_cache.update(preset.get("cacheVariables", {}).keys())
        unknown = sorted(
            key for key in hidden_cache if key not in inventory and not key.startswith("CMAKE_")
        )
        if unknown:
            warnings.append(
                "hidden preset has keys not in any inventory: " + ", ".join(unknown)
            )

    if example is not None:
        example_presets = visible_presets(example)
        for preset in example_presets:
            cache = merged_cache(example, preset)
            missing = sorted(macro for macro in inventory if macro not in cache)
            if missing:
                errors.append(
                    f"CMakePresets_example.json preset '{preset['name']}': missing macros "
                    + ", ".join(missing)
                )
            for macro in sorted(inventory):
                if macro not in cache:
                    continue
                value = str(cache[macro])
                if not PLACEHOLDER.match(value.strip()):
                    errors.append(
                        f"CMakePresets_example.json preset '{preset['name']}': {macro} value {value!r} is not a <PLACEHOLDER>"
                    )
        extra = sorted(
            key
            for key in cache
            if key not in inventory and not key.startswith("CMAKE_")
        ) if example_presets else []
        if extra:
            warnings.append(
                "example preset has keys not in any inventory: " + ", ".join(extra)
            )

    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description="Validate CMake preset macro configuration.")
    parser.add_argument("root", nargs="?", default=".", help="project root directory")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    errors, warnings = check_project(root)

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")

    if errors:
        print(f"\nFAILED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"OK: {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
