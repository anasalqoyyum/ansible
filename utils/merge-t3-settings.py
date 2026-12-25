#!/usr/bin/env python3

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path


def merge(current, shared):
    merged = dict(current)
    for key, value in shared.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def merge_settings(current, shared):
    merged = merge(current, shared)
    # Machines favorite models and disable MCP servers that the others lack.
    for key in ("favorites", "disabledAgentMcpServers"):
        if key in shared:
            local = current.get(key) or []
            merged[key] = local + [item for item in shared[key] if item not in local]
    return merged


def read_object(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def write_atomically(path, settings):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=".settings-")
    temporary = Path(name)
    try:
        with open(descriptor, "w", encoding="utf-8", newline="\n") as file:
            json.dump(settings, file, indent=2, ensure_ascii=False)
            file.write("\n")
        temporary.chmod(mode)
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Merge shared T3 Code settings into a machine's settings.json."
    )
    parser.add_argument("--shared", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    target = Path(os.path.realpath(args.target))
    try:
        shared = read_object(args.shared)
        current = read_object(target) if target.exists() else {}
    except ValueError as error:
        sys.exit(f"Refusing to merge T3 settings into {target}: {error}")

    merged = merge_settings(current, shared)
    if merged == current:
        return
    keys = ", ".join(key for key in shared if merged[key] != current.get(key))
    if args.dry_run:
        print(f"Would update {target}: {keys}")
        return
    write_atomically(target, merged)
    print(f"Updated {target}: {keys}")


if __name__ == "__main__":
    main()
