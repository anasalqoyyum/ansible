#!/usr/bin/env python3

import argparse
import os
import sys
from pathlib import Path


def managed_roots(dotfiles):
    return {
        entry.name
        for package in dotfiles.iterdir()
        if not package.name.startswith(".")
        and not package.is_symlink()
        and package.is_dir()
        for entry in package.iterdir()
    }


def stale_link(link, home, deletions):
    raw = os.readlink(link)
    target = Path(os.path.abspath(link.parent / raw))
    try:
        parts = target.relative_to(home / ".dotfiles").parts
    except ValueError:
        return False
    if len(parts) < 2 or parts[0].startswith("."):
        return False
    if parts[1:] != link.relative_to(home).parts:
        return False
    if raw not in (str(target), os.path.relpath(target, link.parent)):
        return False
    if target in deletions:
        return True
    try:
        target.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return True
    return False


def prune(home, changes, dry_run):
    dotfiles = home / ".dotfiles"
    if dotfiles.is_symlink() or not dotfiles.is_dir():
        raise ValueError(f"Expected a real directory at {dotfiles}")
    # Include roots that disappeared when rsync deleted the last package file.
    deleted = {
        Path(line.split(maxsplit=1)[1].rstrip("\n"))
        for line in changes
        if line.startswith("*deleting ")
    }
    roots = managed_roots(dotfiles)
    roots.update(path.parts[1] for path in deleted if len(path.parts) >= 2)
    pending = {dotfiles / path for path in deleted} if dry_run else set()

    def visit(directory):
        try:
            entries = os.scandir(directory)
        except (FileNotFoundError, NotADirectoryError):
            return
        except PermissionError:
            print(f"Skipping unreadable directory: {directory}", file=sys.stderr)
            return
        with entries:
            for entry in entries:
                if entry.is_symlink():
                    link = Path(entry.path)
                    if stale_link(link, home, pending):
                        if not dry_run:
                            link.unlink()
                        print(f"{'Would unlink' if dry_run else 'Unlinked'} {link}")
                elif entry.name in (".dotfiles", ".git", "node_modules"):
                    continue
                elif directory == home and entry.name not in roots:
                    continue
                elif entry.is_dir(follow_symlinks=False):
                    visit(Path(entry.path))

    visit(home)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    changes = () if sys.stdin.isatty() else sys.stdin
    prune(args.home.resolve(strict=True), changes, args.dry_run)
