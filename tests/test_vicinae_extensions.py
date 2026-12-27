import hashlib
import http.server
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "utils/install-vicinae-extensions.py"
CONFIG_DIR = REPO / "dotfiles/vicinae/.config/vicinae"
MANIFEST_PATH = REPO / "conf/vicinae/extensions.json"


def load_installer():
    spec = importlib.util.spec_from_file_location("install_vicinae_extensions", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


INSTALLER = load_installer()


def build_zip(files: dict[str, bytes | str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            data = content.encode("utf-8") if isinstance(content, str) else content
            archive.writestr(name, data)
    return buf.getvalue()


class MockStoreServer:
    def __init__(self):
        self.routes: dict[str, tuple[int, bytes, str]] = {}
        self.requests: list[str] = []
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                parent.requests.append(self.path)
                entry = parent.routes.get(self.path)
                if entry is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                status, body, content_type = entry
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self) -> str:
        host, port = self.server.server_address
        return f"http://{host}:{port}"

    def set_json(self, path: str, payload: dict):
        self.routes[path] = (
            200,
            json.dumps(payload).encode("utf-8"),
            "application/json",
        )

    def set_bytes(self, path: str, data: bytes):
        self.routes[path] = (200, data, "application/zip")

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class VicinaeExtensionsResolutionTest(unittest.TestCase):
    def test_strip_jsonc_preserves_urls_inside_strings(self):
        text = '// header\n{\n  "url": "https://vault.example.com/", /* block */\n  "ok": true\n}\n'
        parsed = json.loads(INSTALLER.strip_jsonc_comments(text))
        self.assertEqual(parsed, {"url": "https://vault.example.com/", "ok": True})

    def test_os_aware_resolution_separates_platform_extensions(self):
        macos_store, macos_git = INSTALLER.resolve_extensions(
            "macos", CONFIG_DIR, MANIFEST_PATH
        )
        linux_store, linux_git = INSTALLER.resolve_extensions(
            "linux", CONFIG_DIR, MANIFEST_PATH
        )
        win_store, win_git = INSTALLER.resolve_extensions(
            "windows", CONFIG_DIR, MANIFEST_PATH
        )

        macos_specs = {ext.spec for ext in macos_store}
        linux_specs = {ext.spec for ext in linux_store}
        win_specs = {ext.spec for ext in win_store}

        shared_expected = {
            "@jomifepe/store.raycast.bitwarden",
            "@thomaslombart/store.raycast.github",
            "@marcjulian/store.raycast.obsidian",
            "@mattisssa/store.raycast.spotify-player",
            "@lardissone/store.raycast.raindrop-io",
            "@gebeto/store.raycast.translate",
            "@josephschmitt/store.raycast.gif-search",
        }
        self.assertTrue(shared_expected.issubset(macos_specs))
        self.assertTrue(shared_expected.issubset(linux_specs))
        self.assertTrue(shared_expected.issubset(win_specs))

        # macOS only
        self.assertIn("@thomaslombart/store.raycast.apple-reminders", macos_specs)
        self.assertIn("@nhojb/store.raycast.brew", macos_specs)
        self.assertIn("@benvp/store.raycast.audio-device", macos_specs)
        self.assertNotIn("@rastsislaux/store.vicinae.pulseaudio", macos_specs)
        self.assertNotIn("@tiagem/store.vicinae.coffee", macos_specs)

        # Linux only
        self.assertIn("@tiagem/store.vicinae.coffee", linux_specs)
        self.assertIn("@rastsislaux/store.vicinae.pulseaudio", linux_specs)
        self.assertIn("@nino-mau/store.vicinae.hypr", linux_specs)
        self.assertNotIn("@benvp/store.raycast.audio-device", linux_specs)
        self.assertNotIn("@thomaslombart/store.raycast.apple-reminders", linux_specs)
        self.assertNotIn("@nhojb/store.raycast.brew", linux_specs)

        # Windows only
        self.assertIn("@benvp/store.raycast.audio-device", win_specs)
        self.assertIn("@mooxl/store.raycast.coffee", win_specs)
        self.assertIn("@thomas/store.raycast.color-picker", win_specs)
        self.assertNotIn("@thomaslombart/store.raycast.apple-reminders", win_specs)
        self.assertNotIn("@nhojb/store.raycast.brew", win_specs)
        self.assertNotIn("@rastsislaux/store.vicinae.pulseaudio", win_specs)

        # Custom screenshot extension on all three platforms
        self.assertEqual([g.id for g in macos_git], ["vicinae-screenshot"])
        self.assertEqual([g.id for g in linux_git], ["vicinae-screenshot"])
        self.assertEqual([g.id for g in win_git], ["vicinae-screenshot"])


class VicinaeExtensionsInstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="vicinae-ext-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.config_dir = self.root / "config"
        self.config_dir.mkdir()
        self.extensions_dir = self.root / "extensions"
        self.cache_dir = self.root / "cache"
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self.server = MockStoreServer()
        self.addCleanup(self.server.close)

    def write(self, path: Path, text: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def create_git_repo(self) -> Path:
        repo = self.root / "upstream-screenshot"
        repo.mkdir()
        self.write(repo / "package.json", '{"name": "vicinae-screenshot"}\n')
        self.write(
            repo / "scripts/build-helper.mjs",
            'import fs from "node:fs";\n'
            'fs.mkdirSync("assets/bin", { recursive: true });\n'
            'fs.writeFileSync("assets/bin/screenshots-helper", "macos-helper");\n',
        )
        self.write(repo / "assets/icon.png", "png")
        git_env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, env=git_env, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=repo, check=True, env=git_env, capture_output=True)
        subprocess.run(["git", "commit", "-m", "v1"], cwd=repo, check=True, env=git_env, capture_output=True)
        return repo

    def install_fake_node_and_pnpm(self):
        # Fake pnpm handles `pnpm install --frozen-lockfile` and `pnpm exec vici build --out <dir>`
        pnpm = self.bin_dir / "pnpm"
        pnpm.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, shutil, sys\n"
            "args = sys.argv[1:]\n"
            "if args[:2] == ['install', '--frozen-lockfile']:\n"
            "    sys.exit(0)\n"
            "if args[:3] == ['exec', 'vici', 'build'] and '--out' in args:\n"
            "    out = pathlib.Path(args[args.index('--out') + 1])\n"
            "    if out.exists():\n"
            "        shutil.rmtree(out)\n"
            "    out.mkdir(parents=True, exist_ok=True)\n"
            "    shutil.copy('package.json', out / 'package.json')\n"
            "    if pathlib.Path('assets').exists():\n"
            "        shutil.copytree('assets', out / 'assets')\n"
            "    (out / 'search-screenshots.js').write_text('built')\n"
            "    sys.exit(0)\n"
            "sys.exit(f'unexpected pnpm args: {args}')\n",
            encoding="utf-8",
        )
        pnpm.chmod(0o755)

        node = self.bin_dir / "node"
        node.write_text(
            "#!/usr/bin/env python3\n"
            "import pathlib, sys\n"
            "if sys.argv[1:] == ['scripts/build-helper.mjs']:\n"
            "    out = pathlib.Path('assets/bin/screenshots-helper')\n"
            "    out.parent.mkdir(parents=True, exist_ok=True)\n"
            "    out.write_text('compiled-helper')\n"
            "    sys.exit(0)\n"
            "sys.exit(f'unexpected node args: {sys.argv[1:]}')\n",
            encoding="utf-8",
        )
        node.chmod(0o755)

    def run_installer(self, *extra_args: str, check: bool = True) -> subprocess.CompletedProcess:
        env = {**os.environ, "PATH": f"{self.bin_dir}:{os.environ['PATH']}"}
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--config-dir",
                str(self.config_dir),
                "--extensions-dir",
                str(self.extensions_dir),
                "--cache-dir",
                str(self.cache_dir),
                "--raycast-api-base",
                self.server.base_url,
                "--vicinae-api-base",
                self.server.base_url,
                *extra_args,
            ],
            env=env,
            check=check,
            capture_output=True,
            text=True,
        )

    def test_install_idempotency_updates_and_git_commits(self):
        self.install_fake_node_and_pnpm()
        git_repo = self.create_git_repo()

        self.write(
            self.config_dir / "shared.json",
            json.dumps(
                {
                    "favorites": ["@jomifepe/store.raycast.bitwarden:search"],
                    "providers": {},
                }
            ),
        )
        self.write(
            self.config_dir / "settings.linux.json",
            json.dumps({"providers": {"@tiagem/store.vicinae.coffee": {}}}),
        )
        manifest = self.root / "extensions.json"
        self.write(
            manifest,
            json.dumps(
                {
                    "store": {"shared": [], "linux": []},
                    "git": [
                        {
                            "id": "vicinae-screenshot",
                            "repo": str(git_repo),
                            "ref": "main",
                            "platforms": ["macos", "linux", "windows"],
                            "build_helper": "scripts/build-helper.mjs",
                            "helper_binary": "assets/bin/screenshots-helper",
                        }
                    ],
                }
            ),
        )

        raycast_zip_v1 = build_zip(
            {
                "bitwarden/package.json": '{"name": "bitwarden", "version": "1"}',
                "bitwarden/search.js": "v1",
            }
        )
        vicinae_zip_v1 = build_zip(
            {
                "coffee/package.json": '{"name": "coffee", "version": "1"}',
                "coffee/status.js": "v1",
            }
        )
        vicinae_sha_v1 = hashlib.sha256(vicinae_zip_v1).hexdigest()

        self.server.set_json(
            "/extensions/jomifepe/bitwarden",
            {
                "download_url": f"{self.server.base_url}/dl/bitwarden-v1.zip",
                "updated_at": 100,
            },
        )
        self.server.set_bytes("/dl/bitwarden-v1.zip", raycast_zip_v1)
        self.server.set_json(
            "/store/list?page=1&limit=500",
            {
                "extensions": [
                    {
                        "name": "coffee",
                        "author": {"handle": "tiagem"},
                        "downloadUrl": f"{self.server.base_url}/dl/coffee-v1.zip",
                        "checksum": vicinae_sha_v1,
                    }
                ]
            },
        )
        self.server.set_bytes("/dl/coffee-v1.zip", vicinae_zip_v1)

        # Check mode reports all installs without touching disk or hitting store APIs.
        preview = self.run_installer("--platform", "linux", "--manifest", str(manifest), "--check")
        self.assertEqual(
            preview.stdout.splitlines(),
            [
                "WOULD_INSTALL store.raycast.bitwarden",
                "WOULD_INSTALL store.vicinae.coffee",
                "WOULD_INSTALL vicinae-screenshot",
            ],
        )
        self.assertFalse(self.extensions_dir.exists())
        self.assertEqual(self.server.requests, [])

        # Real install on Linux skips macOS Swift helper.
        first = self.run_installer("--platform", "linux", "--manifest", str(manifest))
        self.assertEqual(
            first.stdout.splitlines(),
            [
                "INSTALLED store.raycast.bitwarden",
                "INSTALLED store.vicinae.coffee",
                "INSTALLED vicinae-screenshot",
            ],
        )
        self.assertEqual((self.extensions_dir / "store.raycast.bitwarden/search.js").read_text(), "v1")
        self.assertEqual((self.extensions_dir / "store.vicinae.coffee/status.js").read_text(), "v1")
        self.assertFalse(
            (self.extensions_dir / "vicinae-screenshot/assets/bin/screenshots-helper").exists()
        )

        # Second run is a no-op.
        second = self.run_installer("--platform", "linux", "--manifest", str(manifest))
        self.assertEqual(second.stdout.strip(), "")

        # New upstream commit on vicinae-screenshot triggers automatic update.
        self.write(git_repo / "package.json", '{"name": "vicinae-screenshot", "version": "2"}\n')
        git_env = {
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        subprocess.run(["git", "add", "."], cwd=git_repo, check=True, env=git_env, capture_output=True)
        subprocess.run(["git", "commit", "-m", "v2"], cwd=git_repo, check=True, env=git_env, capture_output=True)

        third = self.run_installer("--platform", "linux", "--manifest", str(manifest))
        self.assertEqual(third.stdout.splitlines(), ["UPDATED vicinae-screenshot"])
        self.assertIn('"version": "2"', (self.extensions_dir / "vicinae-screenshot/package.json").read_text())

        # Store update via --update fetches changed archives only.
        raycast_zip_v2 = build_zip(
            {
                "bitwarden/package.json": '{"name": "bitwarden", "version": "2"}',
                "bitwarden/search.js": "v2",
            }
        )
        self.server.set_json(
            "/extensions/jomifepe/bitwarden",
            {
                "download_url": f"{self.server.base_url}/dl/bitwarden-v2.zip",
                "updated_at": 200,
            },
        )
        self.server.set_bytes("/dl/bitwarden-v2.zip", raycast_zip_v2)

        updated = self.run_installer("--platform", "linux", "--manifest", str(manifest), "--update")
        self.assertEqual(updated.stdout.splitlines(), ["UPDATED store.raycast.bitwarden"])
        self.assertEqual((self.extensions_dir / "store.raycast.bitwarden/search.js").read_text(), "v2")

        # macOS build compiles the Swift helper and bundles it.
        mac_ext_dir = self.root / "mac-extensions"
        self.write(self.config_dir / "settings.macos.json", "{}")
        mac_run = self.run_installer(
            "--platform",
            "macos",
            "--manifest",
            str(manifest),
            "--extensions-dir",
            str(mac_ext_dir),
        )
        self.assertIn("INSTALLED vicinae-screenshot", mac_run.stdout.splitlines())
        self.assertEqual(
            (mac_ext_dir / "vicinae-screenshot/assets/bin/screenshots-helper").read_text(),
            "compiled-helper",
        )

    def test_checksum_mismatch_and_zip_slip_are_rejected(self):
        self.write(self.config_dir / "shared.json", "{}")
        self.write(
            self.config_dir / "settings.linux.json",
            json.dumps({"providers": {"@tiagem/store.vicinae.coffee": {}}}),
        )
        manifest = self.root / "empty-manifest.json"
        self.write(manifest, '{"store": {}, "git": []}')

        bad_zip = build_zip({"coffee/package.json": "{}"})
        self.server.set_json(
            "/store/list?page=1&limit=500",
            {
                "extensions": [
                    {
                        "name": "coffee",
                        "author": {"handle": "tiagem"},
                        "downloadUrl": f"{self.server.base_url}/dl/coffee.zip",
                        "checksum": "0" * 64,
                    }
                ]
            },
        )
        self.server.set_bytes("/dl/coffee.zip", bad_zip)

        result = self.run_installer("--platform", "linux", "--manifest", str(manifest), check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SHA-256 mismatch", result.stderr)
        self.assertFalse((self.extensions_dir / "store.vicinae.coffee").exists())

        traversal_zip = build_zip({"../escape.txt": "nope", "package.json": "{}"})
        with self.assertRaisesRegex(RuntimeError, "Unsafe parent traversal"):
            INSTALLER.extract_zip_to_staging(traversal_zip, self.root / "staging")

    def test_playbooks_and_windows_makefile_target_are_wired(self):
        macos_play = yaml.safe_load((REPO / "local-macos.yml").read_text())[0]
        devbox_play = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        self.assertTrue(
            any(
                task.get("ansible.builtin.import_tasks") == "tasks/vicinae-extensions.yml"
                for task in macos_play["tasks"]
            )
        )
        self.assertTrue(
            any(
                task.get("ansible.builtin.import_tasks") == "tasks/vicinae-extensions.yml"
                and "vicinae" in task.get("tags", [])
                for task in devbox_play["tasks"]
            )
        )

        win_home = self.root / "win-home"
        win_home.mkdir()
        result = subprocess.run(
            [
                "make",
                "-s",
                "--no-print-directory",
                "install-vicinae-extensions-windows",
                f"WINDOWS_HOME={win_home}",
                "DETECTED_WINDOWS_USER=",
                "WINDOWS_USER=fixture",
                "VICINAE_EXTENSIONS_FLAGS=--list",
            ],
            cwd=REPO,
            check=True,
            capture_output=True,
            text=True,
        )
        listing = json.loads(result.stdout)
        self.assertEqual(listing["platform"], "windows")
        self.assertIn("@benvp/store.raycast.audio-device", listing["store"])
        self.assertNotIn("@thomaslombart/store.raycast.apple-reminders", listing["store"])
        self.assertEqual([g["id"] for g in listing["git"]], ["vicinae-screenshot"])


if __name__ == "__main__":
    unittest.main()
