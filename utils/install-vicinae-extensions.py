#!/usr/bin/env python3

import argparse
import dataclasses
import hashlib
import io
import json
import os
import platform as platform_module
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

USER_AGENT = "vicinae/0.31.2"
DEFAULT_RAYCAST_API = "https://backend.raycast.com/api/v1"
DEFAULT_VICINAE_API = "https://api.vicinae.com/v1"
STAMP_FILE = ".ansible-source.json"

STORE_REF_RE = re.compile(
    r"^@(?P<author>[^/:]+)/store\.(?P<store>raycast|vicinae)\.(?P<name>[^/:]+)(?::.*)?$"
)

SETTINGS_FILENAME_BY_PLATFORM = {
    "macos": "settings.macos.json",
    "linux": "settings.linux.json",
    "windows": "settings.win.json",
}


@dataclasses.dataclass(frozen=True)
class StoreExtension:
    store: str
    author: str
    name: str

    @property
    def folder_name(self) -> str:
        return f"store.{self.store}.{self.name}"

    @property
    def spec(self) -> str:
        return f"@{self.author}/store.{self.store}.{self.name}"


@dataclasses.dataclass(frozen=True)
class GitExtension:
    id: str
    repo: str
    ref: str
    platforms: tuple[str, ...]
    build_helper: str | None = None
    helper_binary: str | None = None


def strip_jsonc_comments(text: str) -> str:
    result: list[str] = []
    i = 0
    length = len(text)
    in_string = False
    escape = False

    while i < length:
        ch = text[i]
        if in_string:
            result.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            result.append(ch)
            i += 1
            continue

        if ch == "/" and i + 1 < length and text[i + 1] == "/":
            i += 2
            while i < length and text[i] not in ("\n", "\r"):
                i += 1
            continue

        if ch == "/" and i + 1 < length and text[i + 1] == "*":
            i += 2
            while i + 1 < length and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue

        result.append(ch)
        i += 1

    return "".join(result)


def read_jsonc(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(strip_jsonc_comments(raw))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def parse_store_ref(ref: str) -> StoreExtension | None:
    match = STORE_REF_RE.match(ref.strip())
    if not match:
        return None
    return StoreExtension(
        store=match.group("store"),
        author=match.group("author"),
        name=match.group("name"),
    )


def extract_store_refs_from_settings(settings: dict) -> list[StoreExtension]:
    refs: list[StoreExtension] = []
    favorites = settings.get("favorites")
    if isinstance(favorites, list):
        for item in favorites:
            if isinstance(item, str):
                parsed = parse_store_ref(item)
                if parsed:
                    refs.append(parsed)

    providers = settings.get("providers")
    if isinstance(providers, dict):
        for key in providers:
            if isinstance(key, str):
                parsed = parse_store_ref(key)
                if parsed:
                    refs.append(parsed)

    return refs


def resolve_extensions(
    platform: str,
    config_dir: Path,
    manifest_path: Path | None,
) -> tuple[list[StoreExtension], list[GitExtension]]:
    if platform not in SETTINGS_FILENAME_BY_PLATFORM:
        raise ValueError(f"Unsupported platform: {platform}")

    candidates: list[StoreExtension] = []
    for filename in ("shared.json", SETTINGS_FILENAME_BY_PLATFORM[platform]):
        path = config_dir / filename
        if path.is_file():
            candidates.extend(extract_store_refs_from_settings(read_jsonc(path)))

    git_extensions: list[GitExtension] = []
    if manifest_path is not None and manifest_path.is_file():
        manifest = read_jsonc(manifest_path)
        store_section = manifest.get("store", {})
        if isinstance(store_section, dict):
            for section_name in ("shared", platform):
                entries = store_section.get(section_name, [])
                if not isinstance(entries, list):
                    raise ValueError(
                        f"Expected list for store.{section_name} in {manifest_path}"
                    )
                for entry in entries:
                    parsed = parse_store_ref(str(entry))
                    if not parsed:
                        raise ValueError(
                            f"Invalid store extension reference in {manifest_path}: {entry}"
                        )
                    candidates.append(parsed)

        git_section = manifest.get("git", [])
        if not isinstance(git_section, list):
            raise ValueError(f"Expected list for git in {manifest_path}")
        for entry in git_section:
            if not isinstance(entry, dict):
                raise ValueError(f"Invalid git extension entry in {manifest_path}")
            platforms = tuple(entry.get("platforms", []))
            if platform not in platforms:
                continue
            git_extensions.append(
                GitExtension(
                    id=entry["id"],
                    repo=entry["repo"],
                    ref=entry.get("ref", "main"),
                    platforms=platforms,
                    build_helper=entry.get("build_helper"),
                    helper_binary=entry.get("helper_binary"),
                )
            )

    deduped: list[StoreExtension] = []
    seen_folders: dict[str, StoreExtension] = {}
    for ext in candidates:
        existing = seen_folders.get(ext.folder_name)
        if existing is not None:
            if existing != ext:
                raise ValueError(
                    f"Conflicting store extensions for {ext.folder_name}: "
                    f"{existing.spec} vs {ext.spec}"
                )
            continue
        seen_folders[ext.folder_name] = ext
        deduped.append(ext)

    return deduped, git_extensions


def http_get_bytes(url: str, timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"HTTP {error.code} fetching {url}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Network error fetching {url}: {error.reason}") from error


def http_get_json(url: str, timeout: int = 30) -> dict:
    return json.loads(http_get_bytes(url, timeout=timeout).decode("utf-8"))


def read_stamp(target_dir: Path) -> dict | None:
    stamp_path = target_dir / STAMP_FILE
    if not stamp_path.is_file():
        return None
    try:
        data = json.loads(stamp_path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def write_stamp(target_dir: Path, payload: dict) -> None:
    stamp_path = target_dir / STAMP_FILE
    stamp_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def extract_zip_to_staging(zip_bytes: bytes, staging_dir: Path) -> None:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        infos = [info for info in archive.infolist() if info.filename]
        if not infos:
            raise RuntimeError("Extension archive is empty")

        normalized_parts: list[tuple[zipfile.ZipInfo, list[str]]] = []
        for info in infos:
            raw_name = info.filename.replace("\\", "/")
            if raw_name.startswith("/") or re.match(r"^[A-Za-z]:", raw_name):
                raise RuntimeError(f"Unsafe absolute path in archive: {info.filename}")
            parts = [part for part in raw_name.split("/") if part not in ("", ".")]
            if any(part == ".." for part in parts):
                raise RuntimeError(f"Unsafe parent traversal in archive: {info.filename}")
            normalized_parts.append((info, parts))

        has_root_package = any(parts == ["package.json"] for _, parts in normalized_parts)
        top_levels = {parts[0] for _, parts in normalized_parts if parts}
        strip_first = (not has_root_package) and len(top_levels) == 1

        staging_resolved = staging_dir.resolve()
        for info, parts in normalized_parts:
            rel_parts = parts[1:] if strip_first else parts
            if not rel_parts:
                continue

            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise RuntimeError(f"Refusing symlink inside archive: {info.filename}")

            dest = (staging_dir / Path(*rel_parts)).resolve()
            if not dest.is_relative_to(staging_resolved):
                raise RuntimeError(f"Archive entry escapes staging dir: {info.filename}")

            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue

            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if mode & 0o111:
                dest.chmod((mode & 0o777) or 0o755)

    if not (staging_dir / "package.json").is_file():
        raise RuntimeError("Extracted extension archive is missing package.json")


def remove_tree(path: Path) -> None:
    def handle_remove_readonly(func, target, _exc):
        os.chmod(target, stat.S_IWRITE)
        func(target)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=handle_remove_readonly)
    else:
        shutil.rmtree(path, onerror=handle_remove_readonly)


def atomic_replace_dir(staging_dir: Path, target_dir: Path) -> None:
    backup_dir: Path | None = None
    if target_dir.exists():
        backup_dir = target_dir.parent / f".backup-{target_dir.name}-{os.getpid()}"
        if backup_dir.exists():
            remove_tree(backup_dir)
        target_dir.rename(backup_dir)
    try:
        staging_dir.rename(target_dir)
    except BaseException:
        if backup_dir is not None and backup_dir.exists() and not target_dir.exists():
            backup_dir.rename(target_dir)
        raise
    else:
        if backup_dir is not None and backup_dir.exists():
            remove_tree(backup_dir)


def install_zip_extension(
    extensions_dir: Path,
    folder_name: str,
    zip_bytes: bytes,
    stamp: dict,
) -> None:
    extensions_dir.mkdir(parents=True, exist_ok=True)
    staging_dir = Path(
        tempfile.mkdtemp(prefix=f".staging-{folder_name}-", dir=extensions_dir)
    )
    try:
        extract_zip_to_staging(zip_bytes, staging_dir)
        write_stamp(staging_dir, stamp)
        atomic_replace_dir(staging_dir, extensions_dir / folder_name)
    except BaseException:
        if staging_dir.exists():
            remove_tree(staging_dir)
        raise


def fetch_vicinae_catalog(vicinae_api: str) -> dict[tuple[str, str], dict]:
    base = vicinae_api.rstrip("/")
    catalog: dict[tuple[str, str], dict] = {}
    page = 1
    while True:
        payload = http_get_json(f"{base}/store/list?page={page}&limit=500")
        entries = payload.get("extensions", [])
        for entry in entries:
            author = (entry.get("author") or {}).get("handle")
            name = entry.get("name")
            if author and name:
                catalog[(author, name)] = entry
        pagination = payload.get("pagination") or {}
        if not pagination.get("hasNextPage") or not entries:
            break
        page += 1
    return catalog


def process_store_extension(
    ext: StoreExtension,
    extensions_dir: Path,
    raycast_api: str,
    vicinae_api: str,
    vicinae_catalog_cache: dict[str, dict[tuple[str, str], dict] | None],
    check_mode: bool,
    update: bool,
) -> str | None:
    target_dir = extensions_dir / ext.folder_name
    installed = (target_dir / "package.json").is_file()
    if installed and not update:
        return None
    if not installed and check_mode:
        return f"WOULD_INSTALL {ext.folder_name}"

    stamp = read_stamp(target_dir) if installed else None

    if ext.store == "raycast":
        url = (
            f"{raycast_api.rstrip('/')}/extensions/"
            f"{urllib.parse.quote(ext.author)}/{urllib.parse.quote(ext.name)}"
        )
        meta = http_get_json(url)
        download_url = meta.get("download_url")
        if not download_url:
            raise RuntimeError(f"Raycast API returned no download_url for {ext.spec}")
        updated_at = meta.get("updated_at")
        if installed and stamp is not None and stamp.get("updated_at") == updated_at:
            return None
        action = "UPDATE" if installed else "INSTALL"
        if check_mode:
            return f"WOULD_{action} {ext.folder_name}"
        zip_bytes = http_get_bytes(download_url)
        new_stamp = {
            "source": "raycast",
            "author": ext.author,
            "name": ext.name,
            "updated_at": updated_at,
        }
        install_zip_extension(extensions_dir, ext.folder_name, zip_bytes, new_stamp)
        return f"{action}D {ext.folder_name}" if action == "UPDATE" else f"{action}ED {ext.folder_name}"

    if vicinae_catalog_cache["catalog"] is None:
        vicinae_catalog_cache["catalog"] = fetch_vicinae_catalog(vicinae_api)
    catalog = vicinae_catalog_cache["catalog"]
    entry = catalog.get((ext.author, ext.name))
    if entry is None:
        raise RuntimeError(f"Vicinae Store has no extension matching {ext.spec}")
    download_url = entry.get("downloadUrl")
    checksum = entry.get("checksum")
    if not download_url:
        raise RuntimeError(f"Vicinae Store returned no downloadUrl for {ext.spec}")
    if installed and stamp is not None and checksum and stamp.get("checksum") == checksum:
        return None
    action = "UPDATE" if installed else "INSTALL"
    if check_mode:
        return f"WOULD_{action} {ext.folder_name}"
    zip_bytes = http_get_bytes(download_url)
    if checksum:
        actual = hashlib.sha256(zip_bytes).hexdigest()
        if actual.lower() != checksum.lower():
            raise RuntimeError(
                f"SHA-256 mismatch for {ext.spec}: expected {checksum}, got {actual}"
            )
    new_stamp = {
        "source": "vicinae",
        "author": ext.author,
        "name": ext.name,
        "checksum": checksum,
    }
    install_zip_extension(extensions_dir, ext.folder_name, zip_bytes, new_stamp)
    return f"{action}D {ext.folder_name}" if action == "UPDATE" else f"{action}ED {ext.folder_name}"


def resolve_executable(command: str) -> str:
    resolved = shutil.which(command)
    if resolved is None:
        raise RuntimeError(f"Required executable not found on PATH: {command}")
    return resolved


def run_cmd(argv: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    resolved_argv = [resolve_executable(argv[0]), *argv[1:]]
    return subprocess.run(
        resolved_argv,
        cwd=str(cwd) if cwd else None,
        check=True,
        capture_output=True,
        text=True,
    )


def resolve_remote_commit(repo: str, ref: str) -> str:
    result = run_cmd(["git", "ls-remote", repo, ref])
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and (
            parts[1] == ref
            or parts[1] == f"refs/heads/{ref}"
            or parts[1] == f"refs/tags/{ref}"
        ):
            return parts[0]
    if re.fullmatch(r"[0-9a-f]{40}", ref):
        return ref
    raise RuntimeError(f"Could not resolve ref {ref!r} in {repo}")


def process_git_extension(
    ext: GitExtension,
    platform: str,
    extensions_dir: Path,
    cache_dir: Path,
    check_mode: bool,
    update: bool,
) -> str | None:
    target_dir = extensions_dir / ext.id
    installed = (target_dir / "package.json").is_file()
    stamp = read_stamp(target_dir) if installed else None

    if installed and stamp is None and not update:
        return None
    if not installed and check_mode:
        return f"WOULD_INSTALL {ext.id}"

    remote_commit = resolve_remote_commit(ext.repo, ext.ref)
    if (
        installed
        and stamp is not None
        and stamp.get("commit") == remote_commit
        and stamp.get("platform") == platform
    ):
        return None

    action = "UPDATE" if installed else "INSTALL"
    if check_mode:
        return f"WOULD_{action} {ext.id}"

    cache_dir.mkdir(parents=True, exist_ok=True)
    repo_dir = cache_dir / ext.id
    if (repo_dir / ".git").exists():
        run_cmd(["git", "fetch", "--depth", "1", "origin", ext.ref], cwd=repo_dir)
        run_cmd(["git", "reset", "--hard", "FETCH_HEAD"], cwd=repo_dir)
    else:
        if repo_dir.exists():
            remove_tree(repo_dir)
        run_cmd(
            ["git", "clone", "--depth", "1", "--branch", ext.ref, ext.repo, str(repo_dir)]
        )

    head_commit = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_dir).stdout.strip()
    run_cmd(["pnpm", "install", "--frozen-lockfile"], cwd=repo_dir)

    if platform == "macos":
        if ext.build_helper:
            run_cmd(["node", ext.build_helper], cwd=repo_dir)
    elif ext.helper_binary:
        helper_path = repo_dir / ext.helper_binary
        if helper_path.exists():
            helper_path.unlink()

    extensions_dir.mkdir(parents=True, exist_ok=True)
    run_cmd(
        ["pnpm", "exec", "vici", "build", "--out", str(target_dir.resolve())],
        cwd=repo_dir,
    )
    write_stamp(
        target_dir,
        {
            "source": "git",
            "id": ext.id,
            "repo": ext.repo,
            "ref": ext.ref,
            "commit": head_commit,
            "platform": platform,
        },
    )
    return f"{action}D {ext.id}" if action == "UPDATE" else f"{action}ED {ext.id}"


def default_platform() -> str:
    system = platform_module.system()
    if system == "Darwin":
        return "macos"
    if system == "Windows":
        return "windows"
    return "linux"


def default_extensions_dir(platform: str) -> Path:
    if platform == "windows":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "vicinae" / "data" / "extensions"
        return Path.home() / "AppData" / "Local" / "vicinae" / "data" / "extensions"
    if platform == "macos":
        return Path.home() / ".local" / "share" / "vicinae" / "extensions"
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base / "vicinae" / "extensions"


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Install OS-appropriate Vicinae extensions from settings and manifest."
    )
    parser.add_argument(
        "--platform",
        choices=("macos", "linux", "windows"),
        default=default_platform(),
        help="Target OS profile for settings and extension selection.",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=repo_root / "dotfiles" / "vicinae" / ".config" / "vicinae",
        help="Directory containing shared.json and settings.<os>.json.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=repo_root / "conf" / "vicinae" / "extensions.json",
        help="Manifest for additional store extensions and git extensions.",
    )
    parser.add_argument(
        "--extensions-dir",
        type=Path,
        default=None,
        help="Vicinae extensions directory.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / ".cache" / "vicinae-extensions",
        help="Cache directory for cloned git extensions.",
    )
    parser.add_argument(
        "--raycast-api-base",
        default=DEFAULT_RAYCAST_API,
        help="Override Raycast Store API base URL.",
    )
    parser.add_argument(
        "--vicinae-api-base",
        default=DEFAULT_VICINAE_API,
        help="Override Vicinae Store API base URL.",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Check remote versions and update already-installed extensions.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report extensions that would be installed or updated without modifying disk.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print the resolved extension list for the target platform as JSON and exit.",
    )
    args = parser.parse_args(argv)

    store_exts, git_exts = resolve_extensions(
        platform=args.platform,
        config_dir=args.config_dir,
        manifest_path=args.manifest,
    )

    if args.list:
        print(
            json.dumps(
                {
                    "platform": args.platform,
                    "store": [ext.spec for ext in store_exts],
                    "git": [dataclasses.asdict(ext) for ext in git_exts],
                },
                indent=2,
            )
        )
        return 0

    extensions_dir = args.extensions_dir or default_extensions_dir(args.platform)
    vicinae_catalog_cache: dict[str, dict[tuple[str, str], dict] | None] = {
        "catalog": None
    }
    changes: list[str] = []

    for ext in store_exts:
        change = process_store_extension(
            ext=ext,
            extensions_dir=extensions_dir,
            raycast_api=args.raycast_api_base,
            vicinae_api=args.vicinae_api_base,
            vicinae_catalog_cache=vicinae_catalog_cache,
            check_mode=args.check,
            update=args.update,
        )
        if change:
            changes.append(change)
            print(change)

    for ext in git_exts:
        change = process_git_extension(
            ext=ext,
            platform=args.platform,
            extensions_dir=extensions_dir,
            cache_dir=args.cache_dir,
            check_mode=args.check,
            update=args.update,
        )
        if change:
            changes.append(change)
            print(change)

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        if error.stdout:
            sys.stderr.write(error.stdout)
        if error.stderr:
            sys.stderr.write(error.stderr)
        sys.exit(error.returncode or 1)
    except Exception as error:
        sys.stderr.write(f"install-vicinae-extensions: {error}\n")
        sys.exit(1)
