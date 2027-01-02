import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
TASKS = yaml.safe_load((REPO / "tasks/dotfiles.yml").read_text())


class DotfilesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dotfiles-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.source = self.root / "repo/dotfiles"
        self.dotfiles = self.home / ".dotfiles"
        self.write(self.source / "pi/.pi/agent/settings.json", "managed settings\n")
        self.write(
            self.source / "pi/.pi/agent/extensions/demo/index.js", "managed code\n"
        )
        self.write(self.source / "demo/.config/demo/config.ini", "managed config\n")
        shutil.copy(REPO / "dotfiles/.sync-exclude", self.source / ".sync-exclude")
        for name in ["install", "stow"]:
            shutil.copy(REPO / "dotfiles" / name, self.source / name)
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "DOTFILES": str(self.dotfiles),
            "STOW_FOLDERS": "pi,demo",
            "ANSIBLE_HOME": str(self.root / "ansible-home"),
            "ANSIBLE_LOCAL_TEMP": str(self.root / "ansible-local"),
            "ANSIBLE_REMOTE_TEMP": str(self.root / "ansible-remote"),
        }

    def write(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def run_command(self, argv, **kwargs):
        return subprocess.run(
            [str(arg) for arg in argv],
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
            **kwargs,
        )

    def rsync(self, check=False):
        name = (
            "Preview dotfiles sync changes in check mode"
            if check
            else "Sync dotfiles from repo (idempotent)"
        )
        task = next(task for task in TASKS if task["name"] == name)
        argv = [
            arg.replace("{{ playbook_dir }}/dotfiles/", str(self.source) + "/").replace(
                "{{ lookup('env', 'HOME') }}/.dotfiles/", str(self.dotfiles) + "/"
            )
            for arg in task["ansible.builtin.command"]["argv"]
        ]
        self.dotfiles.mkdir(exist_ok=True)
        return self.run_command(argv)

    def legacy_install(self):
        self.rsync()
        self.run_command(["stow", "-R", "pi", "demo"], cwd=self.dotfiles)

    def preserve(self, dry_run=False):
        argv = [
            sys.executable,
            REPO / "utils/preserve-local-dotfiles.py",
            "--source",
            self.source,
            "--dotfiles",
            self.dotfiles,
            "--target",
            self.home,
        ]
        if dry_run:
            argv.append("--dry-run")
        return self.run_command(argv)

    def restow(self, dry_run=False):
        argv = ["zsh", self.dotfiles / "stow"]
        if dry_run:
            argv.append("--dry-run")
        return self.run_command(argv)

    def sync(self):
        self.preserve()
        self.rsync()
        self.restow()

    def add_runtime_state(self):
        paths = {
            ".pi/agent/auth.json": "fake auth\n",
            ".pi/agent/mcp-auth.json": "fake mcp auth\n",
            ".pi/agent/sessions/session.jsonl": "session fixture\n",
            ".pi/agent/.cache/cache.bin": "cache fixture\n",
            ".pi/agent/vstack/sessions/run.json": "nested session fixture\n",
            ".config/demo/cache/data.bin": "other app cache\n",
        }
        for relative, content in paths.items():
            self.write(self.home / relative, content)
        (self.home / ".pi/agent/auth.json").chmod(0o600)
        return paths

    def assert_runtime_state(self, paths):
        for relative, content in paths.items():
            path = self.home / relative
            self.assertEqual(path.read_text(), content)
            self.assertFalse(path.is_symlink(), relative)
            self.assertTrue(path.resolve().is_relative_to(self.home))
            self.assertFalse(path.resolve().is_relative_to(self.dotfiles), relative)
        self.assertEqual(
            stat.S_IMODE((self.home / ".pi/agent/auth.json").stat().st_mode), 0o600
        )

    def snapshot(self):
        result = {}
        for path in self.home.rglob("*"):
            relative = str(path.relative_to(self.home))
            if path.is_symlink():
                result[relative] = ("link", os.readlink(path))
            elif path.is_file():
                result[relative] = (
                    "file",
                    path.read_bytes(),
                    stat.S_IMODE(path.stat().st_mode),
                )
            else:
                result[relative] = ("directory",)
        return result

    def test_fresh_install_links_only_files_and_preserves_future_runtime_state(self):
        self.sync()
        for relative in [
            ".pi",
            ".pi/agent",
            ".pi/agent/extensions/demo",
            ".config/demo",
        ]:
            self.assertFalse((self.home / relative).is_symlink(), relative)
        settings = self.home / ".pi/agent/settings.json"
        self.assertTrue(settings.is_symlink())
        paths = self.add_runtime_state()
        self.write(self.source / "pi/.pi/agent/settings.json", "updated settings\n")
        self.sync()
        self.assertEqual(settings.read_text(), "updated settings\n")
        self.assert_runtime_state(paths)

    def test_codex_runtime_state_and_managed_browser_skill_survive_updates(self):
        self.env["STOW_FOLDERS"] = "pi,demo,codex,agents"
        self.write(
            self.source / "codex/.codex/config.toml",
            'approval_policy = "never"\nsandbox_mode = "danger-full-access"\n',
        )
        self.write(
            self.source / "agents/.agents/skills/browser-skill/SKILL.md",
            "managed skill\n",
        )
        self.rsync()
        self.run_command(
            ["stow", "-R", "pi", "demo", "codex", "agents"], cwd=self.dotfiles
        )
        paths = {
            ".codex/auth.json": "local codex auth\n",
            ".codex/sessions/run.jsonl": "local session\n",
            ".codex/cache/data.bin": "local cache\n",
        }
        for relative, content in paths.items():
            self.write(self.home / relative, content)
        (self.home / ".codex/auth.json").chmod(0o600)
        self.write(
            self.source / "agents/.agents/skills/browser-skill/SKILL.md",
            "updated managed skill\n",
        )
        for _ in range(2):
            self.sync()
            for relative, content in paths.items():
                path = self.home / relative
                self.assertEqual(path.read_text(), content)
                self.assertFalse(path.resolve().is_relative_to(self.dotfiles))
            self.assertEqual(
                (self.home / ".codex/auth.json").stat().st_mode & 0o777, 0o600
            )
            self.assertEqual(
                (self.home / ".agents/skills/browser-skill/SKILL.md").read_text(),
                "updated managed skill\n",
            )
        self.assertIn(
            'approval_policy = "never"', (self.home / ".codex/config.toml").read_text()
        )
        self.assertIn(
            'sandbox_mode = "danger-full-access"',
            (self.home / ".codex/config.toml").read_text(),
        )

    def test_agents_skills_is_one_link_so_replaced_skills_reach_dotfiles(self):
        self.env["STOW_FOLDERS"] = "agents"
        self.write(self.source / "agents/.agents/skills/old/SKILL.md", "old\n")
        self.write(self.source / "agents/.agents/skills/kept/SKILL.md", "v1\n")
        self.rsync()
        self.run_command(["stow", "-R", "--no-folding", "agents"], cwd=self.dotfiles)
        self.sync()
        skills = self.home / ".agents/skills"
        self.assertEqual(os.readlink(skills), "../.dotfiles/agents/.agents/skills")

        shutil.rmtree(skills / "kept")
        self.write(skills / "kept/SKILL.md", "v2\n")
        self.write(skills / "new/SKILL.md", "new\n")
        shutil.rmtree(skills / "old")

        output = self.root / "copy-output"
        self.write(output / "agents/.agents/skills/old/SKILL.md", "old\n")
        self.copy_local(output)
        copied = output / "agents/.agents/skills"
        self.assertEqual(
            sorted(path.name for path in copied.iterdir()), ["kept", "new"]
        )
        self.assertEqual((copied / "kept/SKILL.md").read_text(), "v2\n")

    def copy_local(self, output):
        self.run_command(
            [
                "make",
                "--no-print-directory",
                "copy-local",
                f"DOTFILES_SRC={output}/",
                f"DOTFILES_DEST={self.dotfiles}/",
                "DETECTED_WINDOWS_USER=",
                "WINDOWS_USER=fixture",
            ],
            cwd=REPO,
        )

    def test_sync_keeps_agents_skills_link_and_skills_missing_from_repo(self):
        self.env["STOW_FOLDERS"] = "agents"
        self.write(self.source / "agents/.agents/skills/demo/SKILL.md", "repo\n")
        self.sync()
        skills = self.home / ".agents/skills"
        self.write(skills / "new/SKILL.md", "new\n")
        for _ in range(2):
            self.sync()
            self.assertEqual(os.readlink(skills), "../.dotfiles/agents/.agents/skills")
            self.assertEqual((skills / "new/SKILL.md").read_text(), "new\n")

    def test_ansible_prunes_only_unchanged_retired_skills_and_their_claude_links(self):
        self.env["STOW_FOLDERS"] = "agents"
        source = self.source / "agents/.agents/skills"
        for name in ("retired", "edited", "link-replaced", "active"):
            self.write(source / name / "SKILL.md", "repo skill\n")

        utils = self.source.parent / "utils"
        utils.mkdir()
        for helper in ("preserve-local-dotfiles.py", "prune-dotfile-skills.py"):
            shutil.copy(REPO / "utils" / helper, utils)
        names = {
            "Ensure .dotfiles directory exists",
            "Preserve local state behind legacy directory symlinks",
            "Sync dotfiles from repo (idempotent)",
            "Preview dotfiles sync changes in check mode",
            "Find repo skill definitions",
            "Mirror repo skills into staged dotfiles",
            "Make scripts executable",
            "Run stow to create symlinks",
            "Ensure Claude skills directory exists",
            "Prune retired repo-managed skills",
            "Find shared agent skills",
            "Link shared agent skills into Claude skills",
        }
        playbook = self.source.parent / "test-skills.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "tasks": [task for task in TASKS if task["name"] in names],
                    }
                ],
                sort_keys=False,
            )
        )
        argv = ["ansible-playbook", "-i", "localhost,", playbook]
        self.run_command(argv)
        shared = self.home / ".agents/skills"
        claude = self.home / ".claude/skills"
        self.assertTrue(shared.is_symlink())
        self.assertTrue((claude / "retired").is_symlink())
        stale = shared / "active/agents/openai.yaml"
        self.write(stale, "stale metadata")
        self.write(shared / "local/SKILL.md", "local skill\n")
        self.write(shared / "edited/SKILL.md", "local edit\n")
        (claude / "synced").symlink_to(shared / "synced")
        self.write(shared / "synced/cloud-skill/SKILL.md", "cloud skill\n")
        (claude / "link-replaced").unlink()
        (claude / "link-replaced").symlink_to(shared / "local")
        (source / "retired").rename(source / "renamed")
        shutil.rmtree(source / "edited")
        shutil.rmtree(source / "link-replaced")

        before = self.snapshot()
        preview = self.run_command(argv + ["--check", "-v"]).stdout
        self.assertIn("active/agents/openai.yaml", preview)
        self.assertIn("Would remove retired skill", preview)
        self.assertIn("Would unlink retired Claude skill", preview)
        self.assertIn("Would move Claude cloud skills", preview)
        self.assertEqual(self.snapshot(), before)

        def prune_result(output):
            return output.split("Prune retired repo-managed skills", 1)[1].split("TASK [", 1)[0]

        self.assertIn("changed: [localhost]", prune_result(self.run_command(argv).stdout))
        self.assertFalse(stale.parent.exists())
        state = json.loads((self.home / ".local/state/ansible/dotfile-skills.json").read_text())
        self.assertIn("active", state[".dotfiles/agents/.agents/skills"])
        self.assertFalse((claude / "synced").is_symlink())
        self.assertFalse((shared / "synced").exists())
        self.write(shared / "synced/SKILL.md", "unmanaged\n")
        output = self.root / "copy-output"
        self.copy_local(output)
        copied = output / "agents/.agents/skills/active"
        self.assertFalse((copied.parent / "synced").exists())
        self.assertTrue((copied / "SKILL.md").is_file())
        self.assertFalse((copied / "agents").exists())
        self.assertFalse((shared / "retired").exists())
        self.assertFalse(os.path.lexists(claude / "retired"))
        self.assertEqual((claude / "renamed/SKILL.md").read_text(), "repo skill\n")
        self.assertEqual((claude / "edited/SKILL.md").read_text(), "local edit\n")
        self.assertEqual(os.readlink(claude / "link-replaced"), str(shared / "local"))
        self.assertEqual((shared / "local/SKILL.md").read_text(), "local skill\n")
        self.assertEqual(
            (claude / "synced/cloud-skill/SKILL.md").read_text(), "cloud skill\n"
        )
        self.assertIn("ok: [localhost]", prune_result(self.run_command(argv).stdout))
        self.assertFalse((claude / "synced").is_symlink())

    def test_skill_prune_keeps_directory_still_reachable_under_a_repo_name(self):
        source = self.source / "agents/.agents/skills"
        staged = self.dotfiles / "agents/.agents/skills"
        self.write(source / "retired/SKILL.md", "repo skill\n")
        self.rsync()
        argv = [
            sys.executable,
            REPO / "utils/prune-dotfile-skills.py",
            "--source", source,
            "--home", self.home,
        ]
        self.run_command(argv)
        (source / "retired").rename(source / "live")
        (staged / "live").symlink_to("retired", target_is_directory=True)
        self.run_command(argv)
        self.assertEqual((staged / "live/SKILL.md").read_text(), "repo skill\n")

    def test_skill_prune_refuses_manifest_traversal_and_symlinked_root(self):
        source = self.source / "agents/.agents/skills"
        staged = self.dotfiles / "agents/.agents/skills"
        self.write(source / "retired/SKILL.md", "repo skill\n")
        self.rsync()
        argv = [
            sys.executable,
            REPO / "utils/prune-dotfile-skills.py",
            "--source", source,
            "--home", self.home,
        ]
        self.run_command(argv)
        shutil.rmtree(source / "retired")
        manifest = self.home / ".local/state/ansible/dotfile-skills.json"
        original = manifest.read_text()
        target = str(staged.relative_to(self.home))
        state = json.loads(original)
        digest = state[target]["retired"]
        victim = staged.parent / "victim"
        shutil.copytree(staged / "retired", victim)
        state[target] = {"../victim": digest}
        manifest.write_text(json.dumps(state))
        before = self.snapshot()
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.run_command(argv)
        self.assertIn("Invalid skill entry", error.exception.stderr)
        self.assertEqual(self.snapshot(), before)

        manifest.write_text(original)
        outside = self.home / "outside"
        staged.rename(outside)
        staged.symlink_to(outside, target_is_directory=True)
        before = self.snapshot()
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.run_command(argv)
        self.assertIn("Expected a real directory", error.exception.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_agents_skills_with_unmanaged_files_is_not_replaced(self):
        self.env["STOW_FOLDERS"] = "agents"
        self.write(self.source / "agents/.agents/skills/demo/SKILL.md", "repo\n")
        self.write(self.home / ".agents/skills/demo/SKILL.md", "local\n")
        with self.assertRaises(subprocess.CalledProcessError):
            self.sync()
        self.assertFalse((self.home / ".agents/skills").is_symlink())
        self.assertEqual(
            (self.home / ".agents/skills/demo/SKILL.md").read_text(), "local\n"
        )

    def test_migration_preserves_auth_sessions_caches_and_other_apps(self):
        self.legacy_install()
        self.assertTrue((self.home / ".pi").is_symlink())
        paths = self.add_runtime_state()
        self.write(
            self.dotfiles / "pi/.pi/agent/extensions/demo/node_modules/dep/index.js",
            "dependency\n",
        )
        self.sync()
        self.assert_runtime_state(paths)
        self.assertFalse((self.home / ".pi").is_symlink())
        self.assertTrue((self.home / ".pi/agent/settings.json").is_symlink())
        self.assertEqual(
            (
                self.dotfiles / "pi/.pi/agent/extensions/demo/node_modules/dep/index.js"
            ).read_text(),
            "dependency\n",
        )
        self.assertEqual(self.preserve().stdout, "")
        self.sync()
        self.assert_runtime_state(paths)

    def test_migration_preserves_runtime_state_even_when_old_copies_exist_in_repo(self):
        self.legacy_install()
        paths = self.add_runtime_state()
        for relative in paths:
            if relative.startswith(".pi/"):
                self.write(self.source / "pi" / relative, "stale repo runtime state\n")
        self.sync()
        self.assert_runtime_state(paths)
        self.assertFalse((self.dotfiles / "pi/.pi/agent/auth.json").exists())
        self.assertFalse((self.dotfiles / "pi/.pi/agent/sessions").exists())
        self.assertFalse((self.dotfiles / "pi/.pi/agent/.cache").exists())
        self.sync()
        self.assert_runtime_state(paths)

    def test_fresh_install_does_not_copy_ignored_runtime_state_from_repo(self):
        for relative in ["auth.json", "sessions/run.jsonl", "cache/package/index.js"]:
            self.write(
                self.source / "pi/.pi/agent" / relative, "stale repo runtime state\n"
            )
        self.sync()
        for relative in ["auth.json", "sessions", "cache"]:
            self.assertFalse((self.home / ".pi/agent" / relative).exists(), relative)
            self.assertFalse(
                (self.dotfiles / "pi/.pi/agent" / relative).exists(), relative
            )

    def test_migration_finds_nested_folded_links_in_shared_directories(self):
        (self.home / ".config").mkdir()
        self.write(self.home / ".config/unmanaged/keep.txt", "local config\n")
        self.legacy_install()
        self.assertFalse((self.home / ".config").is_symlink())
        self.assertTrue((self.home / ".config/demo").is_symlink())
        self.write(self.home / ".config/demo/cache/keep.txt", "local cache\n")
        self.sync()
        self.assertEqual(
            (self.home / ".config/demo/cache/keep.txt").read_text(), "local cache\n"
        )
        self.assertFalse((self.home / ".config/demo/cache").is_symlink())
        self.assertEqual(
            (self.home / ".config/unmanaged/keep.txt").read_text(), "local config\n"
        )

    def test_migration_dry_run_changes_nothing(self):
        self.legacy_install()
        self.add_runtime_state()
        before = self.snapshot()
        result = self.preserve(dry_run=True)
        self.assertIn("Would preserve", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_stow_dry_run_does_not_unfold_directories(self):
        self.legacy_install()
        self.restow(dry_run=True)
        self.assertTrue((self.home / ".pi").is_symlink())
        self.assertTrue((self.home / ".config").is_symlink())

    def test_migration_moves_unmanaged_symlinks_without_following_them(self):
        self.legacy_install()
        external = self.root / "external"
        self.write(external / "keep.txt", "external content\n")
        (self.home / ".pi/agent/runtime-link").symlink_to(external)
        self.sync()
        link = self.home / ".pi/agent/runtime-link"
        self.assertTrue(link.is_symlink())
        self.assertEqual(link.resolve(), external)
        self.assertEqual((external / "keep.txt").read_text(), "external content\n")
        self.assertFalse((self.dotfiles / "pi/.pi/agent/runtime-link").exists())

    def test_unrelated_home_directory_links_are_not_replaced(self):
        self.rsync()
        external = self.root / "external"
        self.write(external / "auth.json", "external auth\n")
        (self.home / ".pi").symlink_to(external)
        result = self.preserve()
        self.assertEqual(result.stdout, "")
        self.assertEqual((self.home / ".pi").resolve(), external)
        self.assertEqual((external / "auth.json").read_text(), "external auth\n")

    def test_absolute_hyprland_file_links_are_repaired_before_stowing(self):
        self.env["STOW_FOLDERS"] = "pi,demo,hyprland"
        paths = [
            ".config/hypr/clipboard-history",
            ".config/hypr/hyprtoolkit.conf",
            ".config/waybar/config.jsonc",
            ".config/waybar/style.css",
        ]
        for relative in paths:
            self.write(self.source / "hyprland" / relative, "managed config\n")
        self.rsync()
        for relative in paths:
            target = self.home / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(self.dotfiles / "hyprland" / relative)

        self.sync()
        for relative in paths:
            target = self.home / relative
            self.assertFalse(os.path.isabs(os.readlink(target)))
            self.assertEqual(target.resolve(), self.dotfiles / "hyprland" / relative)
            self.assertEqual(target.read_text(), "managed config\n")
        self.assertEqual(self.preserve().stdout, "")
        self.sync()

    def test_absolute_directory_links_without_local_state_are_repaired(self):
        self.rsync()
        (self.home / ".pi").symlink_to(self.dotfiles / "pi/.pi")
        self.sync()
        self.assertFalse((self.home / ".pi").is_symlink())
        self.assertEqual(
            (self.home / ".pi/agent/settings.json").read_text(), "managed settings\n"
        )
        self.assertEqual(self.preserve().stdout, "")

    def test_absolute_link_repair_dry_run_changes_nothing(self):
        self.rsync()
        (self.home / ".pi").symlink_to(self.dotfiles / "pi/.pi")
        target = self.home / ".config/demo/config.ini"
        target.parent.mkdir(parents=True)
        target.symlink_to(self.dotfiles / "demo/.config/demo/config.ini")
        before = self.snapshot()
        result = self.preserve(dry_run=True)
        self.assertIn("Would make relative", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_absolute_link_repair_preserves_unrelated_links_and_regular_files(self):
        self.rsync()
        external = self.root / "external.ini"
        self.write(external, "external config\n")
        directory = self.home / ".config/demo"
        directory.mkdir(parents=True)
        target = directory / "config.ini"
        target.symlink_to(external)
        self.assertEqual(self.preserve().stdout, "")
        self.assertEqual(os.readlink(target), str(external))
        self.assertEqual(external.read_text(), "external config\n")

        target.unlink()
        target.write_text("local config\n")
        self.assertEqual(self.preserve().stdout, "")
        self.assertEqual(target.read_text(), "local config\n")

        target.unlink()
        indirect = self.root / "indirect.ini"
        indirect.symlink_to(self.dotfiles / "demo/.config/demo/config.ini")
        target.symlink_to(indirect)
        self.assertEqual(self.preserve().stdout, "")
        self.assertEqual(os.readlink(target), str(indirect))

    def test_auth_exclusions_protect_staging_in_normal_and_check_sync(self):
        self.rsync()
        for name in ["auth.json", "mcp-auth.json"]:
            self.write(self.dotfiles / "pi/.pi/agent" / name, "local auth\n")
            self.write(self.source / "pi/.pi/agent" / name, "must not overwrite auth\n")
        self.assertNotIn("auth.json", self.rsync(check=True).stdout)
        self.rsync()
        for name in ["auth.json", "mcp-auth.json"]:
            self.assertEqual(
                (self.dotfiles / "pi/.pi/agent" / name).read_text(), "local auth\n"
            )

    def test_copy_local_still_excludes_pi_credentials_and_sessions(self):
        self.legacy_install()
        self.add_runtime_state()
        output = self.root / "copy-output"
        output.mkdir()
        self.run_command(
            [
                "make",
                "--no-print-directory",
                "copy-local",
                f"DOTFILES_SRC={output}/",
                f"DOTFILES_DEST={self.dotfiles}/",
                "DETECTED_WINDOWS_USER=",
                "WINDOWS_USER=fixture",
            ],
            cwd=REPO,
        )
        for relative in [
            "auth.json",
            "mcp-auth.json",
            "sessions",
            ".cache",
            "vstack/sessions",
        ]:
            self.assertFalse((output / "pi/.pi/agent" / relative).exists(), relative)
        self.assertTrue((output / "pi/.pi/agent/settings.json").exists())

    def test_sync_rex_windows_imports_only_init_lua(self):
        source = self.root / "Windows home/AppData/Roaming/rex"
        target = self.source / "rex/.config/rex"
        self.write(source / "init.lua", "first\n")
        self.write(source / "state.json", "local state\n")
        argv = [
            "make",
            "-f",
            REPO / "Makefile",
            "sync-rex-windows",
            "WINDOWS_USER=fixture",
            f"WINDOWS_HOME={self.root / 'Windows home'}",
        ]
        self.run_command(argv, cwd=self.source.parent)
        self.assertEqual((target / "init.lua").read_text(), "first\n")
        self.assertFalse((target / "state.json").exists())
        self.write(source / "init.lua", "updated\n")
        self.run_command(argv, cwd=self.source.parent)
        self.assertEqual((target / "init.lua").read_text(), "updated\n")
        (source / "init.lua").unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_command(argv, cwd=self.source.parent)
        self.assertEqual((target / "init.lua").read_text(), "updated\n")

    def test_windows_copy_preserves_runtime_state_on_first_and_repeat_sync(self):
        windows_home = self.root / "windows-home"
        target = windows_home / ".pi"
        self.write(target / "agent/auth.json", "windows auth\n")
        self.write(target / "agent/sessions/run.jsonl", "windows session\n")
        self.write(target / "agent/cache/data.bin", "windows cache\n")
        shutil.copy(
            REPO / "dotfiles/pi/.pi/.gitignore", self.source / "pi/.pi/.gitignore"
        )
        self.write(self.source / "pi/.pi/agent/auth.json", "must not copy repo auth\n")
        script = (REPO / "utils/sync-dotfiles-to-windows.sh").read_text()
        functions = script.split("validate_windows_target() {", 1)[1].split(
            '\nsync_dir "agents"', 1
        )[0]
        command = (
            'set -euo pipefail\nwindows_home="$1"\nvalidate_windows_target() {'
            + functions
            + '\nsync_dir "pi" "$2" "$windows_home/.pi"\n'
        )
        for _ in range(2):
            self.run_command(
                ["bash", "-c", command, "fixture", windows_home, self.source / "pi/.pi"]
            )
            self.assertEqual((target / "agent/auth.json").read_text(), "windows auth\n")
            self.assertEqual(
                (target / "agent/sessions/run.jsonl").read_text(), "windows session\n"
            )
            self.assertEqual(
                (target / "agent/cache/data.bin").read_text(), "windows cache\n"
            )
            self.assertEqual(
                (target / "agent/settings.json").read_text(), "managed settings\n"
            )

    def test_windows_prunes_recorded_skills_in_each_destination(self):
        repo = self.source.parent
        utils = repo / "utils"
        utils.mkdir()
        shutil.copy(REPO / "utils/prune-dotfile-skills.py", utils)
        shutil.copy(REPO / "utils/merge-t3-settings.py", utils)
        self.write(repo / "conf/t3code/settings.json", '{"branchNamingMode": "semantic"}')
        windows_homes = self.home.resolve() / "windows-homes"
        windows_home = windows_homes / "fixture"
        windows_home.mkdir(parents=True)
        script = utils / "sync-dotfiles-to-windows.sh"
        script.write_text(
            (REPO / "utils" / script.name).read_text().replace("/mnt/c/Users", str(windows_homes))
        )
        self.env["WINDOWS_USER"] = "fixture"
        for path in (
            "agents/.agents/AGENTS.md",
            "codex/.codex/config.toml",
            "claude/.claude/settings.json",
            "antigravity/.gemini/antigravity-cli/settings.json",
            "antigravity/.gemini/config/mcp_config.json",
            "t3code/.t3/userdata/keybindings.json",
            "t3code/.t3/userdata/themes/astra-slate.json",
            "mise/.config/mise/config.toml",
            "nvim/.config/nvim/init.lua",
            "herdr/.config/herdr/config.toml",
            "rex/.config/rex/init.lua",
            "ghostty/.config/ghostty/themes/savy-dark",
            "ghostty/.config/ghostty/themes/tokyonight_night",
            "opencode/.config/opencode/opencode.json",
            "starship/.config/starship.toml",
            "zed/.config/zed/settings.json",
            "vicinae/.config/vicinae/shared.json",
            "vicinae/.config/vicinae/settings.win.json",
            "vicinae/.local/share/vicinae/shortcuts/shortcuts.json",
            "vicinae/.local/share/vicinae/scripts/kill-wsl.ps1",
            "komorebi/.config/komorebi/whkdrc",
            "komorebi/.config/komorebi/komorebi.json",
            "komorebi/.config/komorebi/applications.win.json",
            "komorebi/.config/komorebi/komorebi.bar.win.json",
        ):
            self.write(self.source / path, "config fixture\n")
        source = self.source / "agents/.agents/skills"
        self.write(source / "retired/SKILL.md", "repo skill\n")
        self.write(source / "still-here/SKILL.md", "repo skill\n")
        stale = Path("still-here/reference/old.md")
        self.write(source / stale, "old reference\n")
        self.write(source / "synced/SKILL.md", "must stay out\n")
        targets = [
            windows_home / path
            for path in (".agents/skills", ".claude/skills", ".gemini/config/skills")
        ]
        for target in targets:
            self.write(target / "local/SKILL.md", "local skill\n")
        cloud = targets[1] / "synced/cloud-skill/SKILL.md"
        self.write(cloud, "cloud skill\n")
        rex = windows_home / "AppData/Roaming/rex"
        self.write(rex / "init.lua", "old shortcuts\n")
        self.write(rex / "local.lua", "local settings\n")
        t3_userdata = windows_home / ".t3/userdata"
        self.write(t3_userdata / "settings.json", '{"environmentIcon": "tower"}')
        self.write(t3_userdata / "themes/local.json", '{"name": "Local"}\n')

        argv = ["bash", script]
        self.run_command(argv)
        self.assertEqual(
            (rex / "init.lua").read_text(), "config fixture\n"
        )
        self.assertEqual((rex / "local.lua").read_text(), "local settings\n")
        for name in ("savy-dark", "tokyonight_night"):
            theme = windows_home / ".config/ghostty/themes" / name
            self.assertEqual(theme.read_text(), "config fixture\n")
        self.assertEqual(
            json.loads((t3_userdata / "settings.json").read_text()),
            {"environmentIcon": "tower", "branchNamingMode": "semantic"},
        )
        self.assertEqual(
            (t3_userdata / "keybindings.json").read_text(), "config fixture\n"
        )
        self.assertEqual(
            (t3_userdata / "themes/astra-slate.json").read_text(), "config fixture\n"
        )
        self.assertEqual(
            (t3_userdata / "themes/local.json").read_text(), '{"name": "Local"}\n'
        )
        for target in targets:
            self.assertTrue((target / stale).is_file())
            self.assertFalse((target / "synced/SKILL.md").exists())
        (source / stale).unlink()
        (source / stale).parent.rmdir()
        self.write(targets[1] / "retired/local-notes.md", "local addition\n")
        shutil.rmtree(source / "retired")
        before = self.snapshot()
        preview = self.run_command(argv + ["--preview-skill-prune"]).stdout
        self.assertEqual(preview.count("Would remove retired skill"), 2)
        self.assertEqual(preview.count(str(stale)), 3)
        self.assertEqual(self.snapshot(), before)

        missing_source = source.with_name("unavailable")
        source.rename(missing_source)
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_command(argv)
        self.assertEqual(self.snapshot(), before)
        missing_source.rename(source)

        output = self.run_command(argv).stdout
        self.assertEqual(output.count("Removed retired skill"), 2)
        self.assertFalse((targets[0] / "retired").exists())
        self.assertFalse((targets[2] / "retired").exists())
        self.assertEqual((targets[1] / "retired/local-notes.md").read_text(), "local addition\n")
        self.assertEqual(cloud.read_text(), "cloud skill\n")
        state = json.loads((windows_home / ".local/state/ansible/dotfile-skills.json").read_text())
        for target in targets:
            self.assertFalse((target / stale).parent.exists())
            recorded = state[str(target.relative_to(windows_home))]
            self.assertIn("still-here", recorded)
            self.assertNotIn("synced", recorded)
            self.assertEqual((target / "local/SKILL.md").read_text(), "local skill\n")
            self.assertEqual((target / "still-here/SKILL.md").read_text(), "repo skill\n")
        self.assertNotIn("Recorded skill ownership", self.run_command(argv).stdout)

    def test_ansible_runs_migration_before_sync_and_respects_check_mode(self):
        self.legacy_install()
        paths = self.add_runtime_state()
        utils = self.source.parent / "utils"
        utils.mkdir()
        shutil.copy(REPO / "utils/preserve-local-dotfiles.py", utils)
        shutil.copy(REPO / "utils/prune-stow-links.py", utils)
        names = {
            "Ensure .dotfiles directory exists",
            "Preserve local state behind legacy directory symlinks",
            "Sync dotfiles from repo (idempotent)",
            "Preview dotfiles sync changes in check mode",
            "Prune dangling Stow links",
            "Make scripts executable",
            "Run stow to create symlinks",
        }
        playbook = self.source.parent / "test.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "tasks": [task for task in TASKS if task["name"] in names],
                    }
                ],
                sort_keys=False,
            )
        )
        before = self.snapshot()
        argv = ["ansible-playbook", "-i", "localhost,", playbook]
        self.run_command(argv + ["--check"])
        self.assertEqual(self.snapshot(), before)
        self.run_command(argv)
        self.assert_runtime_state(paths)
        self.assertFalse((self.home / ".pi").is_symlink())
        self.run_command(argv)
        self.assert_runtime_state(paths)

        retired = self.home / ".config/demo/config.ini"
        self.assertTrue(retired.is_symlink())
        shutil.rmtree(self.source / "demo")
        self.env["STOW_FOLDERS"] = "pi"
        before = self.snapshot()
        preview = self.run_command(argv + ["--check", "-v"]).stdout
        self.assertIn(f"Would unlink {retired}", preview)
        self.assertEqual(self.snapshot(), before)
        self.run_command(argv)
        self.assertFalse(os.path.lexists(retired))
        self.assert_runtime_state(paths)

    def test_prune_only_dangling_links_with_stow_layout(self):
        self.sync()
        folder = self.home / ".config/old"
        folder.mkdir()
        retired = folder / "retired"
        retired.symlink_to("../../.dotfiles/demo/.config/old/retired")
        absolute = self.home / ".oldrc"
        absolute.symlink_to(self.dotfiles / "old/.oldrc")
        self.write(folder / "local", "local data")
        (folder / "external").symlink_to(self.root / "missing")
        (folder / "alias").symlink_to(self.dotfiles / "demo/.config/old/other")
        (folder / "indirect").symlink_to(retired)
        external = self.root / "external"
        external.mkdir()
        (folder / "nested").symlink_to(external)
        outside = external / "outside"
        outside.symlink_to(self.dotfiles / "demo/.config/old/nested/outside")
        argv = [sys.executable, REPO / "utils/prune-stow-links.py", "--home", self.home]
        before = self.snapshot()
        preview = self.run_command(argv + ["--dry-run"], input="").stdout
        self.assertIn(str(retired), preview)
        self.assertIn(str(absolute), preview)
        self.assertEqual(self.snapshot(), before)
        self.run_command(argv, input="")
        for path in (retired, absolute):
            del before[str(path.relative_to(self.home))]
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(outside.is_symlink())
        self.assertEqual(self.run_command(argv, input="").stdout, "")

    def test_antigravity_settings_seeded_once_without_stow_conflict(self):
        self.env["STOW_FOLDERS"] = "pi,demo,agents,antigravity"
        self.write(
            self.source / "agents/.agents/AGENTS.md",
            "# Global agent guidelines\n",
        )
        self.write(
            self.source / "agents/.agents/skills/demo/SKILL.md",
            "demo skill\n",
        )
        self.write(
            self.source / "antigravity/.gemini/antigravity-cli/settings.json",
            '{\n  "toolPermission": "always-proceed"\n}\n',
        )
        self.write(
            self.source / "antigravity/.gemini/config/mcp_config.json",
            '{\n  "mcpServers": {}\n}\n',
        )
        (self.source / "antigravity/.gemini/GEMINI.md").symlink_to(
            "../../agents/.agents/AGENTS.md"
        )
        self.rsync()

        utils = self.source.parent / "utils"
        utils.mkdir()
        shutil.copy(REPO / "utils/preserve-local-dotfiles.py", utils)
        names = {
            "Ensure .dotfiles directory exists",
            "Preserve local state behind legacy directory symlinks",
            "Sync dotfiles from repo (idempotent)",
            "Preview dotfiles sync changes in check mode",
            "Make scripts executable",
            "Run stow to create symlinks",
            "Ensure Antigravity CLI config directory exists",
            "Seed Antigravity CLI settings on fresh machines",
            "Ensure Antigravity global config directory exists",
            "Check for legacy Antigravity skills.json symlink",
            "Remove legacy Antigravity skills.json symlink",
            "Link shared agent skills directory into Antigravity config",
        }
        playbook = self.source.parent / "test-antigravity.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "tasks": [task for task in TASKS if task["name"] in names],
                    }
                ],
                sort_keys=False,
            )
        )

        target = self.home / ".gemini/antigravity-cli/settings.json"
        skills_link = self.home / ".gemini/config/skills"
        legacy_skills_json = self.home / ".gemini/config/skills.json"
        argv = ["ansible-playbook", "-i", "localhost,", playbook]

        before = self.snapshot()
        self.run_command(argv + ["--check"])
        self.assertEqual(self.snapshot(), before)

        # Simulate a legacy stowed skills.json symlink from an earlier sync.
        legacy_skills_json.parent.mkdir(parents=True, exist_ok=True)
        legacy_skills_json.symlink_to(
            "../../.dotfiles/antigravity/.gemini/config/skills.json"
        )

        # Fresh machine: seeded as a regular 0600 file, mcp_config.json stowed,
        # legacy skills.json symlink removed, and skills linked as one directory.
        self.run_command(argv)
        self.assertTrue((self.home / ".gemini/GEMINI.md").is_symlink())
        self.assertEqual(
            (self.home / ".gemini/GEMINI.md").read_text(), "# Global agent guidelines\n"
        )
        self.assertTrue((self.home / ".gemini/config/mcp_config.json").is_symlink())
        self.assertFalse(os.path.lexists(legacy_skills_json))
        self.assertTrue(skills_link.is_symlink())
        self.assertEqual(os.readlink(skills_link), str(self.home / ".agents/skills"))
        self.assertEqual((skills_link / "demo/SKILL.md").read_text(), "demo skill\n")
        self.assertFalse(target.is_symlink())
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertEqual(
            target.read_text(), '{\n  "toolPermission": "always-proceed"\n}\n'
        )

        # After agy replaces settings.json with local state, re-sync neither conflicts nor overwrites.
        local_content = '{\n  "toolPermission": "always-proceed",\n  "trustedWorkspaces": ["/tmp/ws"]\n}\n'
        target.write_text(local_content)
        self.write(
            self.source / "antigravity/.gemini/antigravity-cli/settings.json",
            '{\n  "toolPermission": "ask"\n}\n',
        )
        self.run_command(argv)
        self.assertFalse(target.is_symlink())
        self.assertEqual(target.read_text(), local_content)
        self.assertTrue(skills_link.is_symlink())
        self.assertEqual(os.readlink(skills_link), str(self.home / ".agents/skills"))

    def test_t3code_keybindings_link_and_settings_merge_keep_machine_values(self):
        self.env["STOW_FOLDERS"] = "t3code"
        repo = self.source.parent
        (repo / "utils").mkdir()
        shutil.copy(REPO / "utils/merge-t3-settings.py", repo / "utils")
        self.write(self.source / "t3code/.t3/userdata/keybindings.json", "[]\n")
        self.write(
            self.source / "t3code/.t3/userdata/themes/astra-slate.json",
            '{"name": "Astra Slate"}\n',
        )
        shared = {
            "usageHistoryRetentionDays": 365,
            "storageCleanup": {"worktreeAfterDays": 8},
            "disabledAgentMcpServers": ["shared-server"],
            "favorites": [{"provider": "codex", "model": "shared"}],
        }
        self.write(repo / "conf/t3code/settings.json", json.dumps(shared))
        self.rsync()

        userdata = self.home / ".t3/userdata"
        keybindings = userdata / "keybindings.json"
        settings = userdata / "settings.json"
        backups = self.home / ".local/state/ansible"
        local = {
            "environmentIcon": "tower",
            "sourceControlHosts": {"example": {"apiToken": "••••••"}},
            "usageHistoryRetentionDays": 92,
            "storageCleanup": {"logsAfterDays": 200},
            "disabledAgentMcpServers": ["local-server"],
            "favorites": [{"provider": "codex", "model": "local"}],
        }
        self.write(keybindings, "local bindings\n")
        self.write(userdata / "themes/local.json", '{"name": "Local"}\n')
        theme = userdata / "themes/astra-slate.json"
        staged_theme = self.home / ".dotfiles/t3code/.t3/userdata/themes/astra-slate.json"
        theme.symlink_to(os.path.relpath(staged_theme, theme.parent))
        self.write(settings, json.dumps(local, ensure_ascii=False))
        settings.chmod(0o640)
        userdata.chmod(0o700)

        names = {
            "Make scripts executable",
            "Ensure the T3 Code userdata directory exists",
            "Check for unmanaged T3 Code keybindings",
            "Back up unmanaged T3 Code keybindings before linking",
            "Run stow to create symlinks",
            "Copy T3 Code themes",
            "Merge shared T3 Code settings",
        }
        tasks = [task for task in TASKS if task["name"] in names]
        self.assertEqual({task["name"] for task in tasks}, names)
        playbook = repo / "test-t3code.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "tasks": tasks,
                    }
                ],
                sort_keys=False,
            )
        )
        argv = ["ansible-playbook", "-i", "localhost,", playbook]

        before = self.snapshot()
        preview = self.run_command(argv + ["--check", "-v"]).stdout
        self.assertIn("Would update", preview)
        self.assertEqual(self.snapshot(), before)

        self.run_command(argv)
        self.assertTrue(keybindings.is_symlink())
        self.assertEqual(keybindings.read_text(), "[]\n")
        self.assertFalse((userdata / "themes").is_symlink())
        self.assertFalse(theme.is_symlink())
        self.assertEqual(theme.read_text(), '{"name": "Astra Slate"}\n')
        self.assertEqual(
            (userdata / "themes/local.json").read_text(), '{"name": "Local"}\n'
        )
        self.assertEqual(
            [path.read_text() for path in backups.glob("t3code-keybindings-*.json")],
            ["local bindings\n"],
        )
        self.assertEqual(
            json.loads(settings.read_text()),
            {
                **local,
                "usageHistoryRetentionDays": 365,
                "storageCleanup": {"logsAfterDays": 200, "worktreeAfterDays": 8},
                "disabledAgentMcpServers": ["local-server", "shared-server"],
                "favorites": local["favorites"] + shared["favorites"],
            },
        )
        self.assertEqual(stat.S_IMODE(settings.stat().st_mode), 0o640)

        merged = settings.read_bytes()
        self.write(
            self.source / "t3code/.t3/userdata/themes/astra-slate.json",
            '{"name": "Astra Slate v2"}\n',
        )
        self.run_command(argv)
        self.assertFalse(theme.is_symlink())
        self.assertEqual(theme.read_text(), '{"name": "Astra Slate v2"}\n')
        self.assertEqual(len(list(backups.iterdir())), 1)
        self.assertEqual(settings.read_bytes(), merged)

        settings.write_text("{broken")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_command(argv)
        self.assertEqual(settings.read_text(), "{broken")

        settings.unlink()
        self.run_command(argv)
        self.assertEqual(json.loads(settings.read_text()), shared)
        self.assertEqual(stat.S_IMODE(settings.stat().st_mode), 0o600)

    def test_vicinae_settings_and_shortcuts_seeded_without_stow_conflict(self):
        self.env["STOW_FOLDERS"] = "pi,demo,vicinae"
        self.write(
            self.source / "vicinae/.config/vicinae/shared.json",
            '{\n  "keybinding": "vim"\n}\n',
        )
        self.write(
            self.source / "vicinae/.config/vicinae/settings.linux.json",
            '{\n  "imports": ["./shared.json"]\n}\n',
        )
        self.write(
            self.source / "vicinae/.config/vicinae/settings.macos.json",
            '{\n  "imports": ["./shared.json"],\n  "global_shortcuts": {"toggle": "cmd+space"}\n}\n',
        )
        self.write(
            self.source / "vicinae/.config/vicinae/settings.win.json",
            '{\n  "imports": ["./shared.json"],\n  "global_shortcuts": {"toggle": "super"}\n}\n',
        )
        self.write(
            self.source / "vicinae/.local/share/vicinae/shortcuts/shortcuts.json",
            '[{"id": "sct_chatgpt"}]\n',
        )
        self.write(
            self.source / "vicinae/.local/share/vicinae/scripts/kill-wsl.ps1",
            "wsl --shutdown\n",
        )
        self.rsync()

        utils = self.source.parent / "utils"
        utils.mkdir()
        shutil.copy(REPO / "utils/preserve-local-dotfiles.py", utils)
        names = {
            "Ensure .dotfiles directory exists",
            "Preserve local state behind legacy directory symlinks",
            "Sync dotfiles from repo (idempotent)",
            "Preview dotfiles sync changes in check mode",
            "Make scripts executable",
            "Run stow to create symlinks",
            "Ensure Vicinae config directory exists",
            "Seed Vicinae settings on fresh machines",
            "Ensure Vicinae shortcuts directory exists",
            "Seed Vicinae shortcuts on fresh machines",
        }
        playbook = self.source.parent / "test-vicinae.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "tasks": [task for task in TASKS if task["name"] in names],
                    }
                ],
                sort_keys=False,
            )
        )

        argv = ["ansible-playbook", "-i", "localhost,", playbook]
        before = self.snapshot()
        self.run_command(argv + ["--check"])
        self.assertEqual(self.snapshot(), before)

        self.run_command(argv)
        shared = self.home / ".config/vicinae/shared.json"
        settings = self.home / ".config/vicinae/settings.json"
        shortcuts = self.home / ".local/share/vicinae/shortcuts/shortcuts.json"
        self.assertTrue(shared.is_symlink())
        self.assertEqual(shared.read_text(), '{\n  "keybinding": "vim"\n}\n')
        self.assertFalse(settings.is_symlink())
        self.assertEqual(settings.read_text(), '{\n  "imports": ["./shared.json"]\n}\n')
        self.assertFalse(shortcuts.is_symlink())
        self.assertEqual(shortcuts.read_text(), '[{"id": "sct_chatgpt"}]\n')
        for excluded in [
            ".config/vicinae/settings.win.json",
            ".config/vicinae/settings.macos.json",
            ".config/vicinae/settings.linux.json",
            ".local/share/vicinae/scripts/kill-wsl.ps1",
        ]:
            self.assertFalse(os.path.lexists(self.home / excluded), excluded)

        # Local GUI edits survive subsequent syncs without Stow conflicts.
        local_settings = '{\n  "imports": ["./shared.json"],\n  "theme": {"dark": {"name": "custom"}}\n}\n'
        local_shortcuts = '[{"id": "sct_chatgpt", "openCount": 5}]\n'
        settings.write_text(local_settings)
        shortcuts.write_text(local_shortcuts)
        self.run_command(argv)
        self.assertEqual(settings.read_text(), local_settings)
        self.assertEqual(shortcuts.read_text(), local_shortcuts)

        # Verify make sync-vicinae-windows pulls Windows Vicinae files back into the repo.
        win_home = self.root / "win-home"
        win_vicinae = win_home / "AppData/Local/vicinae"
        self.write(win_vicinae / "config/shared.json", '{"keybinding": "vim"}\n')
        self.write(
            win_vicinae / "config/settings.json",
            '{"global_shortcuts": {"toggle": "super"}}\n',
        )
        self.write(
            win_vicinae / "data/shortcuts/shortcuts.json", '[{"id": "sct_raindrop"}]\n'
        )
        self.write(win_vicinae / "data/scripts/kill-wsl.ps1", "wsl --shutdown\n")
        pulled = self.root / "pulled-vicinae"
        self.run_command(
            [
                "make",
                "--no-print-directory",
                "sync-vicinae-windows",
                f"WINDOWS_HOME={win_home}",
                f"VICINAE_WINDOWS_DIR={win_vicinae}",
                f"VICINAE_DOTFILES_DIR={pulled}",
                "DETECTED_WINDOWS_USER=",
                "WINDOWS_USER=fixture",
            ],
            cwd=REPO,
        )
        self.assertEqual(
            (pulled / ".config/vicinae/shared.json").read_text(),
            '{"keybinding": "vim"}\n',
        )
        self.assertEqual(
            (pulled / ".config/vicinae/settings.win.json").read_text(),
            '{"global_shortcuts": {"toggle": "super"}}\n',
        )
        self.assertEqual(
            (pulled / ".local/share/vicinae/shortcuts/shortcuts.json").read_text(),
            '[{"id": "sct_raindrop"}]\n',
        )
        self.assertEqual(
            (pulled / ".local/share/vicinae/scripts/kill-wsl.ps1").read_text(),
            "wsl --shutdown\n",
        )


if __name__ == "__main__":
    unittest.main()
