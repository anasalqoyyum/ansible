#!/usr/bin/env python3

import argparse
import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path


STAGED_SKILLS = Path(".dotfiles/agents/.agents/skills")
CLAUDE_SKILLS = Path(".claude/skills")
WINDOWS_SKILLS = (Path(".agents/skills"), CLAUDE_SKILLS, Path(".gemini/config/skills"))
STATE = Path(".local/state/ansible/dotfile-skills.json")


def directory_under(home, relative):
    path = home
    for part in relative.parts:
        path /= part
        if path.is_symlink() or (path.exists() and not path.is_dir()):
            raise ValueError(f"Expected a real directory at {path}")
    return path


def fingerprint(directory):
    if directory.is_symlink() or not directory.is_dir():
        return None

    entries = []

    def scan(parent):
        for path in sorted(parent.iterdir()):
            name = path.relative_to(directory).as_posix()
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                entries.append((name, "link", os.readlink(path)))
            elif stat.S_ISDIR(mode):
                entries.append((name, "directory"))
                if not scan(path):
                    return False
            elif stat.S_ISREG(mode):
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(65536), b""):
                        digest.update(block)
                entries.append((name, "file", digest.hexdigest()))
            else:
                return False
        return True

    if scan(directory):
        return hashlib.sha256(json.dumps(entries).encode()).hexdigest()
    return None


def read_state(path, targets):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Expected a regular state file at {path}")
    if not path.exists():
        return {str(target): {} for target in targets}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.keys() != {str(target) for target in targets}:
        raise ValueError(f"Unexpected targets in {path}")
    for skills in state.values():
        if not isinstance(skills, dict) or any(
            not name
            or Path(name).name != name
            or name in {".", ".."}
            or "\0" in name
            or not isinstance(digest, str)
            or len(digest) != 64
            for name, digest in skills.items()
        ):
            raise ValueError(f"Invalid skill entry in {path}")
    return state


def write_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            json.dump(state, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def claude_link_to_skill(home, staged, name):
    shared_skills = home / ".agents/skills"
    if shared_skills.resolve() != staged or (home / ".claude").is_symlink():
        return None
    claude_skills = home / CLAUDE_SKILLS
    if claude_skills.is_symlink():
        return None
    link = claude_skills / name
    if link.is_symlink() and os.readlink(link) == str(shared_skills / name):
        return link
    return None


def restore_claude_synced(home, staged, dry_run):
    link = claude_link_to_skill(home, staged, "synced")
    if link is None:
        return
    source = staged / "synced"
    if source.is_symlink() or (source.exists() and not source.is_dir()):
        raise ValueError(f"Expected a real directory at {source}")
    if not source.exists():
        if not dry_run:
            link.unlink()
        print(f"{'Would unlink' if dry_run else 'Unlinked'} broken Claude link: {link}")
        return
    if not dry_run:
        link.unlink()
        try:
            source.rename(link)
        except OSError:
            link.symlink_to(home / ".agents/skills/synced")
            raise
    print(f"{'Would move' if dry_run else 'Moved'} Claude cloud skills to {link}")


def prune(source, home, windows, dry_run):
    source_entries = {entry.name: entry for entry in source.iterdir()}
    source_digests = {name: fingerprint(entry) for name, entry in source_entries.items()}
    targets = WINDOWS_SKILLS if windows else (STAGED_SKILLS,)
    state_path = directory_under(home, STATE.parent) / STATE.name
    previous = read_state(state_path, targets)
    current = {}
    retired = []
    for target in targets:
        directory = directory_under(home, target)
        if target == STAGED_SKILLS:
            restore_claude_synced(home, directory, dry_run)
        reserved = {"synced"} if target in (CLAUDE_SKILLS, STAGED_SKILLS) else set()
        current[str(target)] = {
            name: digest
            for name, digest in source_digests.items()
            if name.casefold() not in reserved
            and digest is not None
            and fingerprint(directory / name) == digest
        }
        old = previous[str(target)]
        live_paths = [directory / name for name in source_entries]
        for name in sorted(old.keys() - source_entries.keys()):
            if name.casefold() in reserved:
                continue
            path = directory / name
            remove = fingerprint(path) == old[name]
            # A case-only rename can address the same directory on macOS and Windows.
            if remove and any(live.exists() and path.samefile(live) for live in live_paths):
                continue
            if not remove and os.path.lexists(path):
                print(f"Keeping locally changed retired skill: {path}")
                continue
            link = None if windows else claude_link_to_skill(home, directory, name)
            retired.append((path, remove, link))

    for path, remove, link in retired:
        if remove:
            if not dry_run:
                shutil.rmtree(path)
            print(f"{'Would remove' if dry_run else 'Removed'} retired skill: {path}")
        if link is not None:
            if not dry_run:
                link.unlink()
            print(f"{'Would unlink' if dry_run else 'Unlinked'} retired Claude skill: {link}")

    if not dry_run and current != previous:
        write_state(state_path, current)
        print(f"Recorded skill ownership in {state_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--home", required=True, type=Path)
    parser.add_argument("--windows", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        home = args.home.resolve(strict=True)
        prune(args.source, home, args.windows, args.dry_run)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
