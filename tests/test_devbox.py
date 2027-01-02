import grp
import hashlib
import json
import os
import pwd
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]


class DevboxTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="devbox-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.t3code_images = {}
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "ANSIBLE_HOME": str(self.root / "ansible"),
            "ANSIBLE_LOCAL_TEMP": str(self.root / "ansible/tmp"),
            "ANSIBLE_REMOTE_TEMP": str(self.root / "remote"),
            "ANSIBLE_NOCOLOR": "1",
        }

    def tasks(self, filename):
        return yaml.safe_load((REPO / "tasks" / filename).read_text())

    def play(self, tasks, variables=None, check=False, tags=None, handlers=None):
        playbook = self.root / "test.yml"
        playbook.write_text(
            yaml.safe_dump(
                [
                    {
                        "name": "Test devbox behavior in a temporary home",
                        "hosts": "localhost",
                        "connection": "local",
                        "gather_facts": False,
                        "vars": {
                            "ansible_facts": {"user_dir": str(self.home)},
                            **(variables or {}),
                        },
                        "tasks": tasks,
                        "handlers": handlers or [],
                    }
                ],
                sort_keys=False,
            )
        )
        argv = ["ansible-playbook", "-i", "localhost,", str(playbook), "--diff"]
        if check:
            argv.append("--check")
        if tags:
            argv += ["--tags", tags]
        return subprocess.run(
            argv, env=self.env, capture_output=True, text=True, check=True
        ).stdout

    def assert_no_changes(self, output):
        self.assertRegex(output, r"changed=0\s+unreachable=0\s+failed=0")

    def test_t3_desktop_client_disables_embedded_server_and_preserves_preferences(self):
        tasks = self.tasks("devbox-t3code-client.yml")
        settings = self.home / ".t3/userdata/desktop-settings.json"

        self.play(tasks, check=True)
        self.assertFalse(settings.exists())
        self.play(tasks)
        self.assertEqual(json.loads(settings.read_text()), {"localEnvironmentEnabled": False})

        preferences = {
            "localEnvironmentEnabled": True,
            "mainWindowBounds": {"x": 42, "y": 12, "width": 800, "height": 600},
            "serverExposureMode": "network-accessible",
            "futureSetting": ["keep"],
        }
        settings.write_text(json.dumps(preferences))
        self.play(tasks, check=True)
        self.assertEqual(json.loads(settings.read_text()), preferences)
        self.play(tasks)
        self.assertEqual(
            json.loads(settings.read_text()),
            {**preferences, "localEnvironmentEnabled": False},
        )
        self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
        self.assert_no_changes(self.play(tasks))

    def test_openbot_requires_its_explicit_tag(self):
        profile = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        imports = [
            task for task in profile["tasks"]
            if task.get("ansible.builtin.import_tasks") == "tasks/devbox-openbot.yml"
        ]
        self.assertEqual(len(imports), 1)
        imports[0]["ansible.builtin.import_tasks"] = str(
            REPO / "tasks/devbox-openbot.yml"
        )
        playbook = self.root / "openbot-tags.yml"
        playbook.write_text(yaml.safe_dump([{
            "name": "Test OpenBot tag selection",
            "hosts": "localhost",
            "gather_facts": False,
            "tasks": imports,
        }]))
        for tags in [None, "all", "devbox", "install", "devbox-recovery", "openbot"]:
            with self.subTest(tags=tags):
                argv = ["ansible-playbook", str(playbook), "--list-tasks"]
                if tags:
                    argv += ["--tags", tags]
                result = subprocess.run(
                    argv, env=self.env, capture_output=True, text=True, check=True
                )
                self.assertEqual(
                    "Run the OpenBot installer with its dedicated service user" in result.stdout,
                    tags == "openbot",
                )

    def test_openbot_install_checks_checksum_and_preserves_existing_server(self):
        provision = self.tasks("devbox-openbot.yml")[0]
        self.assertTrue(provision.pop("become"))
        cache = self.root / "cache"
        drop_in = self.root / "openbot.service.d"
        cli = self.root / "openbot"
        unit = self.root / "openbot.service"
        mode = self.root / "mode"
        user = self.root / "service-user"
        runs = self.root / "install-runs"
        fixture = self.root / "installer.sh"
        fixture.write_text(
            '#!/bin/bash\n'
            'set -eu\n'
            '[ "$*" = "--user openbot" ]\n'
            '[ -z "$OPENBOT_CLAIM" ]\n'
            f'echo installed >> "{runs}"\n'
            f'printf "self\\n" > "{mode}"\n'
            f'printf "openbot\\n" > "{user}"\n'
            f'touch "{unit}"\n'
            f'printf "#!/bin/sh\\nexit 0\\n" > "{cli}"\n'
            f'chmod 755 "{cli}"\n'
        )
        provision["vars"] = {
            "devbox_openbot_installer": str(cache / "install-server.sh"),
            "devbox_openbot_drop_in": str(drop_in),
        }
        tasks = provision["block"]
        by_name = {task["name"]: task for task in tasks}
        account = by_name["Look up the OpenBot account"]["ansible.builtin.command"]
        account["argv"] = [
            "/bin/sh", "-c",
            f'test -f "{user}" || exit 2; '
            'echo "openbot:x:999:999::/var/lib/openbot:/bin/bash"',
        ]
        groups = by_name["Validate an existing OpenBot service account"]["block"][0]
        groups["ansible.builtin.command"]["argv"] = ["printf", "%s", "openbot"]
        by_name["Check for the installed OpenBot command"]["ansible.builtin.stat"]["path"] = str(cli)
        by_name["Check for the installed OpenBot service"]["ansible.builtin.stat"]["path"] = str(unit)
        identity = by_name["Require a compatible existing OpenBot installation"]["block"][0]
        identity["ansible.builtin.command"]["argv"] = ["cat", str(mode), str(user)]
        install = by_name["Install the OpenBot self-hosted server"]["block"]
        download = install[1]["ansible.builtin.get_url"]
        download["url"] = fixture.as_uri()
        digest = f"sha256:{hashlib.sha256(fixture.read_bytes()).hexdigest()}"
        download["checksum"] = digest
        for task in [*tasks, *install]:
            for module in ("ansible.builtin.file", "ansible.builtin.copy", "ansible.builtin.get_url"):
                if module in task:
                    self.assertEqual(task[module].pop("owner"), "root")
                    self.assertEqual(task[module].pop("group"), "root")
        service = by_name["Enable and start the OpenBot system service"]
        self.assertEqual(service.pop("ansible.builtin.systemd_service")["name"], "openbot.service")
        service["ansible.builtin.command"] = {"argv": ["/bin/true"]}
        service["changed_when"] = False
        status = by_name["Wait for OpenBot to answer on its control socket"]
        status["ansible.builtin.command"]["argv"] = [str(cli), "status"]
        variables = {"ansible_facts": {"user_id": "devbox-test"}}

        self.play([provision], variables, check=True)
        self.assertFalse(cache.exists())
        self.assertFalse(drop_in.exists())
        self.assertFalse(runs.exists())

        download["checksum"] = "sha256:" + "0" * 64
        with self.assertRaises(subprocess.CalledProcessError):
            self.play([provision], variables)
        self.assertFalse(runs.exists())

        download["checksum"] = digest
        self.play([provision], variables)
        self.assertEqual(runs.read_text(), "installed\n")
        self.assertEqual((drop_in / "10-devbox-memory.conf").read_text(), "[Service]\nMemoryMax=8G\n")
        self.assertEqual((cache / "install-server.sh").stat().st_mode & 0o777, 0o600)

        fixture.unlink()
        self.assert_no_changes(self.play([provision], variables))
        self.assert_no_changes(self.play([provision], variables, check=True))
        self.assertEqual(runs.read_text(), "installed\n")

        groups["ansible.builtin.command"]["argv"] = ["printf", "%s", "openbot docker"]
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play([provision], variables)
        self.assertIn("not the dedicated service account", error.exception.stdout)
        groups["ansible.builtin.command"]["argv"] = ["printf", "%s", "openbot"]
        mode.write_text("hosted\n")
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play([provision], variables)
        self.assertIn("Only a self-hosted OpenBot installation", error.exception.stdout)
        self.assertEqual(runs.read_text(), "installed\n")

    def test_rtl8852be_workaround_refreshes_stale_boot_images(self):
        tasks = self.tasks("devbox-rtw89.yml")
        detect, configure = tasks
        configure.pop("become")
        driver_options, network_options, stat, find, rebuild = configure["block"]
        driver_config = self.root / "rtw89.conf"
        network_config = self.root / "wifi-powersave.conf"
        boot_image = self.root / "initrd.img-test"
        boot_image.touch()
        os.utime(boot_image, (1, 1))

        for task, path in [
            (driver_options, driver_config),
            (network_options, network_config),
        ]:
            copy = task["ansible.builtin.copy"]
            copy["dest"] = str(path)
            self.assertEqual(copy.pop("owner"), "root")
            self.assertEqual(copy.pop("group"), "root")
        stat["ansible.builtin.stat"]["path"] = str(driver_config)
        find["ansible.builtin.find"]["paths"] = str(self.root)
        rebuild["ansible.builtin.command"]["argv"] = ["touch", str(boot_image)]

        self.assertEqual(
            detect["ansible.builtin.command"]["argv"], ["lspci", "-Dn", "-d", "10ec:b852"]
        )
        detect["ansible.builtin.command"]["argv"] = ["printf", "%s", ""]
        self.assert_no_changes(self.play(tasks))
        self.assertFalse(driver_config.exists())

        detect["ansible.builtin.command"]["argv"][-1] = "0000:03:00.0 0280: 10ec:b852"
        self.play(tasks, check=True)
        self.assertFalse(driver_config.exists())
        self.play(tasks)
        self.assertEqual(
            driver_config.read_text(),
            "options rtw89_core disable_ps_mode=y\n"
            "options rtw89_pci disable_clkreq=y disable_aspm_l1=y disable_aspm_l1ss=y\n",
        )
        self.assertEqual(network_config.read_text(), "[connection]\nwifi.powersave = 2\n")
        self.assertGreaterEqual(boot_image.stat().st_mtime, driver_config.stat().st_mtime)
        self.assert_no_changes(self.play(tasks))

        os.utime(boot_image, (1, 1))
        self.play(tasks)
        self.assertGreaterEqual(boot_image.stat().st_mtime, driver_config.stat().st_mtime)

    def test_power_management_persists_and_applies_swappiness(self):
        tasks = self.tasks("devbox-power.yml")
        persist, apply = [
            task
            for task in tasks
            if task["name"]
            in {
                "Set virtual memory swappiness to 10",
                "Apply virtual memory swappiness to the running kernel",
            }
        ]
        config = self.root / "99-swappiness.conf"
        for task in [persist, apply]:
            task.pop("become")
        copy = persist["ansible.builtin.copy"]
        self.assertEqual(copy.pop("owner"), "root")
        self.assertEqual(copy.pop("group"), "root")
        copy["dest"] = str(config)
        apply["ansible.builtin.command"]["argv"] = ["/bin/true"]

        self.play([persist, apply], check=True)
        self.assertFalse(config.exists())
        output = self.play([persist, apply])
        self.assertRegex(output, r"changed=2\s+unreachable=0\s+failed=0")
        self.assertEqual(config.read_text(), "vm.swappiness=10\n")
        self.assertEqual(config.stat().st_mode & 0o777, 0o644)
        self.assert_no_changes(self.play([persist, apply]))
        self.assert_no_changes(self.play([persist, apply], check=True))

        config.write_text("vm.swappiness=60\n")
        output = self.play([persist, apply])
        self.assertRegex(output, r"changed=2\s+unreachable=0\s+failed=0")
        self.assertEqual(config.read_text(), "vm.swappiness=10\n")

    def test_passwordless_sudo_requires_its_explicit_tag_in_the_devbox_profile(self):
        names = [t["name"] for t in self.tasks("devbox-passwordless-sudo.yml")]
        profile = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        profile["tasks"] = [
            task
            for task in profile["tasks"]
            if task.get("ansible.builtin.import_tasks")
            == "tasks/devbox-passwordless-sudo.yml"
        ]
        self.assertEqual(len(profile["tasks"]), 1)
        profile["tasks"][0]["ansible.builtin.import_tasks"] = str(
            REPO / "tasks/devbox-passwordless-sudo.yml"
        )
        profile.pop("handlers")
        profile.pop("pre_tasks")
        playbook = self.root / "tag-selection.yml"
        playbook.write_text(yaml.safe_dump([profile]))
        for tags in [
            None,
            "all",
            "devbox",
            "install",
            "devbox-apps",
            "devbox-passwordless-sudo",
        ]:
            with self.subTest(tags=tags):
                argv = [
                    "ansible-playbook",
                    str(playbook),
                    "--list-tasks",
                ]
                if tags:
                    argv += ["--tags", tags]
                result = subprocess.run(argv, env=self.env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in names:
                    self.assertEqual(
                        name in result.stdout, tags == "devbox-passwordless-sudo"
                    )

    def test_passwordless_sudo_check_apply_validation_and_revoke(self):
        tasks = self.tasks("devbox-passwordless-sudo.yml")
        policy = self.root / "99-devbox-nopasswd"
        for task in tasks:
            task.pop("become", None)
            if "ansible.builtin.copy" in task:
                module = task["ansible.builtin.copy"]
                self.assertEqual(module["owner"], "root")
                self.assertEqual(module["group"], "root")
                module.pop("owner")
                module.pop("group")
                module["dest"] = str(policy)
            if "ansible.builtin.file" in task:
                task["ansible.builtin.file"]["path"] = str(policy)
        variables = {"ansible_facts": {"user_id": "devbox-test", "user_uid": 1000}}
        self.play(tasks, variables, check=True)
        self.assertFalse(policy.exists())
        self.play(tasks, variables)
        expected = "devbox-test ALL=(ALL:ALL) NOPASSWD: ALL\n"
        self.assertEqual(policy.read_text(), expected)
        self.assertEqual(policy.stat().st_mode & 0o777, 0o440)
        self.assert_no_changes(self.play(tasks, variables))
        self.assert_no_changes(self.play(tasks, variables, check=True))

        enable = next(t for t in tasks if "ansible.builtin.copy" in t)
        enable["ansible.builtin.copy"]["content"] = "invalid sudoers rule\n"
        with self.assertRaises(subprocess.CalledProcessError):
            self.play(tasks, variables)
        self.assertEqual(policy.read_text(), expected)

        for disabled in [False, "false"]:
            with self.subTest(disabled=disabled):
                variables["devbox_passwordless_sudo_enabled"] = disabled
                self.play(tasks, variables, check=True)
                self.assertTrue(policy.exists())
                self.play(tasks, variables)
                self.assertFalse(policy.exists())
                self.assert_no_changes(self.play(tasks, variables))
                policy.write_text(expected)

    def test_passwordless_sudo_rejects_root_and_unsafe_account_names(self):
        task = self.tasks("devbox-passwordless-sudo.yml")[0]
        for user, uid in [("root", 0), ("dev ALL=(ALL) ALL", 1000)]:
            with self.subTest(user=user):
                with self.assertRaises(subprocess.CalledProcessError):
                    self.play(
                        [task],
                        {"ansible_facts": {"user_id": user, "user_uid": uid}},
                    )

    def test_repository_roots_check_mode_and_repeat_apply(self):
        tasks = self.tasks("devbox-directories.yml")
        self.play(tasks, check=True)
        self.assertFalse((self.home / "repo").exists())
        self.play(tasks)
        self.assertTrue((self.home / "repo/worktrees").is_dir())
        self.assert_no_changes(self.play(tasks))
        self.assert_no_changes(self.play(tasks, check=True))
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), ["repo"])

    def test_cliproxyapi_bootstrap_preserves_management_key_and_custom_configuration(self):
        names = {
            "Create private CLIProxyAPI directories",
            "Check for existing CLIProxyAPI configuration",
            "Initialize CLIProxyAPI management key",
            "Initialize CLIProxyAPI configuration without replacing existing credentials",
        }
        tasks = [t for t in self.tasks("devbox-cliproxyapi.yml") if t["name"] in names]
        for task in tasks:
            task.pop("notify", None)
        config_dir = self.home / ".config/cliproxyapi"
        self.play(tasks, check=True)
        self.assertFalse(config_dir.exists())

        self.play(tasks)
        key_file = config_dir / "management-key"
        config_file = config_dir / "config.yaml"
        key = key_file.read_text().strip()
        config = yaml.safe_load(config_file.read_text())
        self.assertEqual(len(key), 64)
        self.assertEqual(config["management"]["secret-key"], key)
        self.assertFalse(config["management"]["disable-control-panel"])
        self.assertFalse(config["management"]["allow-remote"])
        self.assertEqual(config["server"]["host"], "127.0.0.1")
        self.assertNotEqual(config["access"]["api-keys"][0], key)
        self.assertEqual(config["oauth"]["excluded-models"], {"antigravity": ["*"]})
        for path in [key_file, config_file]:
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

        config["management"]["secret-key"] = "$2a$existing-password-hash"
        config["server"]["port"] = 18317
        customized = yaml.safe_dump(config)
        config_file.write_text(customized)
        credentials = self.home / ".cli-proxy-api/provider.json"
        credentials.write_text('{"token": "credential-fixture"}\n')
        self.assert_no_changes(self.play(tasks))
        self.assert_no_changes(self.play(tasks, check=True))
        self.assertEqual(key_file.read_text().strip(), key)
        self.assertEqual(config_file.read_text(), customized)
        self.assertEqual(credentials.read_text(), '{"token": "credential-fixture"}\n')
        key_file.unlink()
        self.assert_no_changes(self.play(tasks))
        self.assertFalse(key_file.exists())
        self.assertEqual(config_file.read_text(), customized)

    def test_cliproxyapi_rerun_recovers_a_missed_restart(self):
        binary = self.home / ".local/share/cliproxyapi/cli-proxy-api"
        binary.parent.mkdir(parents=True)
        shutil.copyfile("/bin/sh", binary)
        binary.chmod(0o755)
        processes = []

        def start():
            process = subprocess.Popen(
                [str(binary), "-c", "read -r line"], stdin=subprocess.PIPE
            )
            processes.append(process)
            return process

        def stop():
            for process in processes:
                if process.poll() is None:
                    process.terminate()
                process.wait()
                process.stdin.close()

        self.addCleanup(stop)
        old_process = start()
        replacement = binary.with_suffix(".new")
        shutil.copyfile(binary, replacement)
        replacement.chmod(0o755)
        replacement.replace(binary)
        self.assertTrue(os.readlink(f"/proc/{old_process.pid}/exe").endswith(" (deleted)"))

        pid_file = self.root / "pid"
        pid_file.write_text(str(old_process.pid) + "\n")
        commands = self.root / "bin"
        commands.mkdir()
        systemctl = commands / "systemctl"
        systemctl.write_text(
            "#!/bin/sh\nset -eu\n"
            'test "$*" = "--user show cli-proxy-api.service --property=MainPID --value"\n'
            f'cat "{pid_file}"\n'
        )
        systemctl.chmod(0o755)
        self.env["PATH"] = f"{commands}:{self.env['PATH']}"
        tasks = self.tasks("devbox-cliproxyapi.yml")
        start_index = next(
            i
            for i, task in enumerate(tasks)
            if task["name"] == "Enable and start CLIProxyAPI"
        )
        tasks = tasks[start_index + 1 :]
        restarted = self.root / "restarted"
        handlers = [
            {
                "name": "Restart CLIProxyAPI",
                "ansible.builtin.copy": {
                    "dest": str(restarted),
                    "content": "restart requested\n",
                    "mode": "0600",
                },
            }
        ]
        variables = {
            "ansible_facts": {
                "user_dir": str(self.home),
                "user_uid": os.getuid(),
            },
        }
        output = self.play(tasks, variables, handlers=handlers)
        self.assertIn("RUNNING HANDLER [Restart CLIProxyAPI]", output)
        self.assertTrue(restarted.exists())

        restarted.unlink()
        self.assert_no_changes(self.play(tasks, variables, check=True, handlers=handlers))
        self.assertFalse(restarted.exists())

        old_process.terminate()
        old_process.wait()
        pid_file.write_text(str(start().pid) + "\n")
        self.assert_no_changes(self.play(tasks, variables, handlers=handlers))
        self.assertFalse(restarted.exists())
        self.assert_no_changes(self.play(tasks, variables, check=True, handlers=handlers))

    def test_public_key_enrollment_preserves_existing_keys(self):
        # Fixture is a valid public key, never a private credential.
        public_key = (REPO / ".ssh/id_ed25519.pub").read_text().strip()
        source = self.root / "client.pub"
        source.write_text(public_key + "\n")
        ssh_dir = self.home / ".ssh"
        ssh_dir.mkdir()
        authorized = ssh_dir / "authorized_keys"
        existing = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFixture existing-client"
        authorized.write_text(existing + "\n")
        names = {
            "Ensure SSH directory exists",
            "Require a single OpenSSH public key",
            "Validate the OpenSSH public key blob",
            "Authorize the existing public key without replacing other keys",
        }
        tasks = [
            t for t in self.tasks("openssh-native-setup.yml") if t["name"] in names
        ]
        variables = {"devbox_authorized_key_file": str(source)}
        self.play(tasks, variables, check=True)
        self.assertEqual(authorized.read_text(), existing + "\n")
        self.play(tasks, variables)
        self.assertEqual(authorized.read_text().splitlines(), [existing, public_key])
        self.assertEqual(authorized.stat().st_mode & 0o777, 0o600)
        self.assertEqual(ssh_dir.stat().st_mode & 0o777, 0o700)
        self.assert_no_changes(self.play(tasks, variables))
        self.assert_no_changes(self.play(tasks, variables, check=True))

    def test_invalid_public_key_is_rejected_before_enrollment(self):
        source = self.root / "invalid.pub"
        source.write_text("ssh-ed25519 AAAA\n")
        ssh_dir = self.home / ".ssh"
        ssh_dir.mkdir()
        authorized = ssh_dir / "authorized_keys"
        existing = (REPO / ".ssh/id_ed25519.pub").read_text()
        authorized.write_text(existing)
        names = {
            "Require a single OpenSSH public key",
            "Validate the OpenSSH public key blob",
            "Authorize the existing public key without replacing other keys",
        }
        tasks = [
            t for t in self.tasks("openssh-native-setup.yml") if t["name"] in names
        ]
        for check in [False, True]:
            with self.subTest(check=check):
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(
                        tasks,
                        {"devbox_authorized_key_file": str(source)},
                        check=check,
                    )
                self.assertIn(
                    "Validate the OpenSSH public key blob", error.exception.stdout
                )
                self.assertNotIn("ssh-ed25519 AAAA", error.exception.stdout)
                self.assertEqual(authorized.read_text(), existing)

    def test_ssh_validation_rejects_matching_authentication_overrides(self):
        host_key = self.root / "host-key"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(host_key)],
            check=True,
            capture_output=True,
        )
        config = self.root / "sshd_config"
        config.write_text(
            f"HostKey {host_key}\n"
            "PubkeyAuthentication yes\n"
            "PasswordAuthentication no\n"
            "KbdInteractiveAuthentication no\n"
            "AuthenticationMethods publickey\n"
            "PermitRootLogin no\n"
        )
        baseline = config.read_text()
        names = {
            "Inspect effective SSH authentication settings",
            "Require effective key-only SSH authentication",
        }
        tasks = [
            t for t in self.tasks("openssh-native-setup.yml") if t["name"] in names
        ]
        inspection = tasks[0]
        inspection["become"] = False
        inspection["ansible.builtin.command"]["argv"] = (
            "{{ ['/usr/sbin/sshd', '-T', '-f', sshd_config] + item }}"
        )
        user = pwd.getpwuid(os.getuid()).pw_name
        group = grp.getgrgid(os.getgid()).gr_name
        variables = {
            "sshd_config": str(config),
            "ansible_facts": {"user_id": user},
            "devbox_ssh_client_address": "100.100.100.100",
            "devbox_ssh_client_host": "client.example.com",
        }
        self.assert_no_changes(self.play(tasks, variables))
        for condition in [
            f"User {user}",
            f"Group {group}",
            "Address 100.100.100.100",
            "Host client.example.com",
        ]:
            with self.subTest(condition=condition):
                config.write_text(
                    baseline + f"Match {condition}\n"
                    "  PasswordAuthentication yes\n"
                    "  AuthenticationMethods password\n"
                )
                global_settings = subprocess.run(
                    ["/usr/sbin/sshd", "-T", "-f", str(config)],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.splitlines()
                self.assertIn("passwordauthentication no", global_settings)
                self.assertIn("authenticationmethods publickey", global_settings)
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, variables)
                self.assertIn(
                    "Existing sshd configuration overrides devbox authentication",
                    error.exception.stdout,
                )

    def test_vault_copies_do_not_expose_decrypted_files_in_diffs(self):
        password_file = self.root / "vault-password"
        password_file.write_text("test-only-vault-password\n")
        self.env["ANSIBLE_VAULT_PASSWORD_FILE"] = str(password_file)
        source_dir = self.root / "source"
        (source_dir / ".ssh").mkdir(parents=True)
        private = source_dir / ".ssh/test-key"
        config = source_dir / ".ssh/config"
        secrets = ["PRIVATE-KEY-FIXTURE-NOT-A-REAL-KEY", "PRIVATE-SSH-CONFIG-FIXTURE"]
        for path, secret in zip([private, config], secrets):
            path.write_text(secret + "\n")
            subprocess.run(
                ["ansible-vault", "encrypt", str(path)],
                env=self.env,
                check=True,
                capture_output=True,
                text=True,
            )
        (source_dir / ".ssh/test-key.pub").write_text("public-key-fixture\n")
        tasks = self.tasks("ssh.yml")
        # Existing shared tasks locate SSH config using playbook_dir.
        for task in tasks:
            module = task.get("copy", task.get("stat", {}))
            for key in ["src", "path"]:
                if key in module:
                    module[key] = module[key].replace(
                        "{{ playbook_dir }}", str(source_dir)
                    )
        variables = {
            "source_key": str(private),
            "dest_key": str(self.home / ".ssh/id_ed25519"),
        }
        for check in [True, False, False, True]:
            output = self.play(tasks, variables, check=check, tags="ssh")
            for secret in secrets:
                self.assertNotIn(secret, output)
        self.assertEqual((self.home / ".ssh/id_ed25519").read_text(), secrets[0] + "\n")
        self.assertEqual((self.home / ".ssh/config").read_text(), secrets[1] + "\n")
        self.assertEqual((self.home / ".ssh/id_ed25519").stat().st_mode & 0o777, 0o600)
        self.assertTrue(private.read_bytes().startswith(b"$ANSIBLE_VAULT;"))

    def test_claude_uses_the_managed_browser_skill(self):
        skill = self.home / ".agents/skills/browser-skill"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("repository-managed skill\n")
        (self.home / ".claude/skills").mkdir(parents=True)
        names = {
            "Check for a standalone Claude BrowserSkill copy",
            "Preserve a standalone Claude BrowserSkill copy before linking",
            "Find shared agent skills",
            "Link shared agent skills into Claude skills",
        }
        tasks = [t for t in self.tasks("dotfiles.yml") if t["name"] in names]
        self.play(tasks)
        target = self.home / ".claude/skills/browser-skill"
        self.assertTrue(target.is_symlink())
        self.assertEqual(target.resolve(), skill)
        (skill / "SKILL.md").write_text("updated managed skill\n")
        self.assert_no_changes(self.play(tasks))
        self.assertEqual((target / "SKILL.md").read_text(), "updated managed skill\n")

    def test_standalone_claude_skill_is_backed_up_without_losing_customizations(self):
        skill = self.home / ".agents/skills/browser-skill"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("repository skill\n")
        standalone = self.home / ".claude/skills/browser-skill"
        standalone.mkdir(parents=True)
        (standalone / "SKILL.md").write_text("legacy customized skill\n")
        names = {
            "Check for a standalone Claude BrowserSkill copy",
            "Preserve a standalone Claude BrowserSkill copy before linking",
            "Find shared agent skills",
            "Link shared agent skills into Claude skills",
        }
        tasks = [t for t in self.tasks("dotfiles.yml") if t["name"] in names]
        self.play(tasks, check=True)
        self.assertFalse(standalone.is_symlink())
        self.play(tasks)
        self.assertTrue(standalone.is_symlink())
        backup = self.home / ".local/state/ansible/browser-skill-claude-backup/SKILL.md"
        self.assertEqual(backup.read_text(), "legacy customized skill\n")
        self.assertEqual((standalone / "SKILL.md").read_text(), "repository skill\n")
        self.assert_no_changes(self.play(tasks))

    def test_github_extensions_wait_for_authentication_and_upgrade_on_rerun(self):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text("""#!/usr/bin/env bash
set -euo pipefail
case "$1 $2" in
  "auth status")
    if [ -f "$HOME/stale-account" ]; then
      case " $* " in *" --active "*) ;; *) exit 1 ;; esac
      case " $* " in *" --hostname github.com "*) ;; *) exit 1 ;; esac
    fi
    test -f "$HOME/authenticated"
    ;;
  "extension list") cat "$HOME/installed-extensions" 2>/dev/null || true ;;
  "extension install")
    printf '%s\\n' "$3" >> "$HOME/installed-extensions"
    cp "$HOME/available-extension-version" "$HOME/${3##*/}.version"
    ;;
  "extension upgrade") cp "$HOME/available-extension-version" "$HOME/$3.version" ;;
  *) exit 2 ;;
esac
""")
        gh.chmod(0o755)
        self.env["PATH"] = str(bin_dir) + os.pathsep + self.env["PATH"]
        tasks = self.tasks("git-setup.yml")
        output = self.play(tasks)
        self.assertIn("Run gh auth login", output)
        installed = self.home / "installed-extensions"
        self.assertFalse(installed.exists())
        (self.home / "authenticated").touch()
        (self.home / "stale-account").touch()
        available = self.home / "available-extension-version"
        available.write_text("1.0.0")
        self.play(tasks)
        self.assertEqual(
            installed.read_text().splitlines(), ["dlvhdr/gh-dash", "github/gh-stack"]
        )
        for name in ["gh-dash", "gh-stack"]:
            self.assertEqual((self.home / f"{name}.version").read_text(), "1.0.0")
        available.write_text("2.0.0")
        self.play(tasks, check=True)
        for name in ["gh-dash", "gh-stack"]:
            self.assertEqual((self.home / f"{name}.version").read_text(), "1.0.0")
        self.play(tasks)
        for name in ["gh-dash", "gh-stack"]:
            self.assertEqual((self.home / f"{name}.version").read_text(), "2.0.0")
        self.assertEqual(
            installed.read_text().splitlines(), ["dlvhdr/gh-dash", "github/gh-stack"]
        )

    def application_tasks(self, releases):
        self.env["XDG_CONFIG_HOME"] = str(self.home / ".config")
        self.env["XDG_DATA_HOME"] = str(self.home / ".local/share")
        t3code_images = self.t3code_images

        class Handler(BaseHTTPRequestHandler):
            def respond(self, send_body):
                payload = (
                    releases[self.path]
                    if self.path in releases
                    else t3code_images[self.path]
                )
                binary = isinstance(payload, bytes)
                body = (
                    payload
                    if binary
                    else json.dumps(payload)
                    .replace(
                        "https://example.com/t3-",
                        f"http://127.0.0.1:{self.server.server_port}/t3-",
                    )
                    .encode()
                )
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "application/octet-stream" if binary else "application/json",
                )
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if send_body:
                    self.wfile.write(body)

            def do_GET(self):
                self.respond(True)

            def do_HEAD(self):
                self.respond(False)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.application_url = f"http://127.0.0.1:{server.server_port}"
        tasks = yaml.safe_load(
            (REPO / "tasks/devbox-apps.yml")
            .read_text()
            .replace("/opt/helium", str(self.root / "opt/helium"))
            .replace("/opt/vicinae", str(self.root / "opt/vicinae"))
            .replace("/usr/local", str(self.root / "usr/local"))
            .replace("/usr/bin/google-chrome-stable", str(self.root / "chrome"))
            .replace(
                "/etc/apparmor.d/devbox-t3code-appimage",
                str(self.root / "t3code-apparmor"),
            )
            .replace(
                "/etc/modules-load.d/uinput.conf",
                str(self.root / "uinput-module.conf"),
            )
            .replace(
                "/etc/udev/rules.d/99-uinput.rules",
                str(self.root / "99-uinput.rules"),
            )
        )
        for entry in tasks:
            entry.pop("become", None)
            for task in entry.get("block", [entry]):
                task.pop("become", None)
                if "ansible.builtin.uri" in task:
                    task["ansible.builtin.uri"]["url"] = task["ansible.builtin.uri"][
                        "url"
                    ].replace("https://api.github.com", self.application_url)
                if task["name"] in {
                    "Load uinput kernel module on boot",
                    "Configure /dev/uinput udev rule for Wayland input",
                }:
                    module = task["ansible.builtin.copy"]
                    self.assertEqual(module.pop("owner"), "root")
                    self.assertEqual(module.pop("group"), "root")
                if task["name"] == "Add development user to the input group":
                    user = task.pop("ansible.builtin.user")
                    self.assertEqual(user["groups"], ["input"])
                    self.assertTrue(user["append"])
                    task["ansible.builtin.debug"] = {"msg": "input-group"}
                if task["name"] == "Reload udev rules for /dev/uinput":
                    task.pop("ansible.builtin.shell")
                    task["ansible.builtin.debug"] = {"msg": "reload-udev"}
                if (
                    task["name"]
                    == "Allow T3 Code AppImage to use the Electron user namespace sandbox"
                ):
                    module = task["ansible.builtin.copy"]
                    self.assertEqual(module.pop("owner"), "root")
                    self.assertEqual(module.pop("group"), "root")
                if task["name"] == "Load the T3 Code AppImage sandbox policy":
                    argv = task["ansible.builtin.command"]["argv"]
                    self.assertEqual(argv[1], "--replace")
                    argv[1] = "--skip-kernel-load"
                if "ansible.builtin.apt" in task:
                    package = task.pop("ansible.builtin.apt")
                    task["ansible.builtin.debug"] = {
                        "msg": package.get("deb", package.get("name"))
                    }
                if "ansible.builtin.deb822_repository" in task:
                    repository = task.pop("ansible.builtin.deb822_repository")
                    task["ansible.builtin.debug"] = {"msg": repository["uris"]}
        return tasks

    def t3code_appimage(self, version):
        return (
            "#!/bin/sh\n"
            "set -eu\n"
            'if [ "$1" = --appimage-extract ]; then\n'
            '  test "$2" = usr/share/icons/hicolor/512x512/apps/t3code.png\n'
            "  mkdir -p squashfs-root/usr/share/icons/hicolor/512x512/apps\n"
            f"  printf 't3code-icon-{version}' > squashfs-root/usr/share/icons/hicolor/512x512/apps/t3code.png\n"
            "else\n"
            '  printf "%s\\n" "$@"\n'
            "fi\n"
        ).encode()

    def nightly_release(self, version, published_at, draft=False):
        image = self.t3code_appimage(version)
        self.t3code_images[f"/t3-{version}-x86_64.AppImage"] = image
        return {
            "tag_name": f"v{version}",
            "draft": draft,
            "published_at": published_at,
            "assets": [
                {"name": f"T3-Code-{version}-amd64.deb"},
                {"name": f"T3-Code-{version}-arm64.AppImage"},
                {
                    "name": f"T3-Code-{version}-x86_64.AppImage",
                    "browser_download_url": f"https://example.com/t3-{version}-x86_64.AppImage",
                    "digest": f"sha256:{hashlib.sha256(image).hexdigest()}",
                },
            ],
        }

    def test_ghostty_selects_the_matching_release(self):
        ghostty_path = "/repos/mkasberg/ghostty-ubuntu/releases/latest"
        releases = {
            ghostty_path: {
                "assets": [
                    {
                        "name": f"ghostty_1.3.1_{arch}_{ubuntu}.deb",
                        "browser_download_url": f"https://example.com/ghostty-{arch}-{ubuntu}.deb",
                    }
                    for arch, ubuntu in [
                        ("amd64", "24.04"),
                        ("arm64", "26.04"),
                        ("amd64", "26.04"),
                    ]
                ]
            },
        }
        tasks = self.application_tasks(releases)
        output = self.play(tasks, tags="ghostty")
        self.assertIn("wl-clipboard", output)
        self.assertIn("https://example.com/ghostty-amd64-26.04.deb", output)
        self.assert_no_changes(self.play(tasks, check=True, tags="ghostty"))

    def test_t3code_appimage_install_update_and_protocol_arguments(self):
        path = "/repos/pingdotgg/t3code/releases?per_page=100"
        releases = {
            path: [
                self.nightly_release("0.0.10-nightly.1", "2026-04-01T00:00:00Z"),
                self.nightly_release("0.0.12", "2026-04-04T00:00:00Z"),
                self.nightly_release(
                    "0.0.10-nightly.3", "2026-04-03T00:00:00Z", draft=True
                ),
                self.nightly_release("0.0.10-nightly.2", "2026-04-02T00:00:00Z"),
            ]
        }
        tasks = self.application_tasks(releases)
        installed = self.home / ".local/share/t3code/t3code.AppImage"
        data = self.home / ".config/t3code-v2/session-fixture"
        data.parent.mkdir(parents=True)
        data.write_text("preserve user data")
        mimeapps = self.home / ".config/mimeapps.list"
        mimeapps.write_text(
            "[Default Applications]\n"
            "x-scheme-handler/t3code=com.t3tools.T3Code.desktop\n"
        )
        old_handler = self.home / ".local/share/applications/com.t3tools.T3Code.desktop"
        old_handler.parent.mkdir(parents=True)
        old_handler.write_text(
            "[Desktop Entry]\nType=Application\nName=T3 Code\n"
            'Exec="/opt/T3 Code (Nightly)/t3code" %U\n'
            "NoDisplay=true\nMimeType=x-scheme-handler/t3code;\n"
        )
        (old_handler.parent / "mimeinfo.cache").write_text(
            "[MIME Cache]\nx-scheme-handler/t3code=com.t3tools.T3Code.desktop;t3code.desktop;\n"
        )
        self.play(tasks, check=True, tags="t3code")
        self.assertFalse(installed.exists())
        self.play(tasks, tags="t3code")
        self.assertEqual(
            installed.read_bytes(), self.t3code_appimage("0.0.10-nightly.2")
        )
        self.assertEqual(installed.stat().st_mode & 0o777, 0o755)
        self.assertEqual(installed.stat().st_uid, os.getuid())
        self.assertTrue(os.access(installed.parent, os.W_OK))
        launcher = self.home / ".local/bin/t3code"
        desktop = self.home / ".local/share/applications/t3code.desktop"
        self.assertIn(f'Exec=/usr/bin/env "{launcher}" %U', desktop.read_text())
        self.assertIn(
            "x-scheme-handler/t3code;x-scheme-handler/t3code-dev;", desktop.read_text()
        )
        self.assertNotIn("--no-sandbox", launcher.read_text() + desktop.read_text())
        for scheme in ["t3code", "t3code-dev"]:
            result = subprocess.run(
                ["xdg-mime", "query", "default", f"x-scheme-handler/{scheme}"],
                env=self.env,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(result.stdout.strip(), "t3code.desktop")
        arguments = ["t3code://open/a path?x=1&y=2", "--example"]
        result = subprocess.run(
            [str(launcher), *arguments], capture_output=True, text=True, check=True
        )
        self.assertEqual(result.stdout.splitlines(), arguments)
        icon = self.home / ".local/share/icons/t3code.png"
        self.assertEqual(icon.read_text(), "t3code-icon-0.0.10-nightly.2")
        policy = self.root / "t3code-apparmor"
        self.assertIn(
            f'profile devbox-t3code-appimage "{installed}"', policy.read_text()
        )
        self.assertIn("userns,", policy.read_text())
        self.assert_no_changes(self.play(tasks, tags="t3code"))
        self.assert_no_changes(self.play(tasks, check=True, tags="t3code"))
        policy.unlink()
        self.play(tasks, tags="t3code")
        self.assertTrue(policy.exists())
        icon.unlink()
        self.play(tasks, tags="t3code")
        self.assertEqual(icon.read_text(), "t3code-icon-0.0.10-nightly.2")
        releases[path].append(
            self.nightly_release("0.0.10-nightly.4", "2026-04-05T00:00:00Z")
        )
        self.play(tasks, check=True, tags="t3code")
        self.assertEqual(
            installed.read_bytes(), self.t3code_appimage("0.0.10-nightly.2")
        )
        self.play(tasks, tags="t3code")
        self.assertEqual(
            installed.read_bytes(), self.t3code_appimage("0.0.10-nightly.4")
        )
        self.assertEqual(icon.read_text(), "t3code-icon-0.0.10-nightly.4")
        self.assertEqual(data.read_text(), "preserve user data")
        self.assert_no_changes(self.play(tasks, tags="t3code"))

    def test_t3code_rejects_unsafe_home_paths_before_installation(self):
        guard = self.tasks("devbox-apps.yml")[-1]["block"][0]
        for home in [
            "/home/a user",
            "/home/a$USER",
            '/home/a"quoted',
            "/home/a%U",
            "/home/a\\path",
            "/home/a`command`",
            "/home/anas\n",
        ]:
            with self.subTest(home=home):
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play([guard], {"ansible_facts": {"user_dir": home}})
                self.assertIn("requires an absolute home path", error.exception.stdout)

    def test_t3code_rejects_missing_and_mismatched_checksums_before_removal(self):
        path = "/repos/pingdotgg/t3code/releases?per_page=100"
        release = self.nightly_release("0.0.10-nightly.1", "2026-04-01T00:00:00Z")
        asset = release["assets"][-1]
        releases = {path: [release]}
        tasks = self.application_tasks(releases)
        for digest in [None, "sha256:" + "0" * 64]:
            with self.subTest(digest=digest):
                asset["digest"] = digest
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, tags="t3code")
                expected = "missing its SHA-256" if digest is None else "did not match"
                self.assertIn(expected, error.exception.stdout)
                self.assertNotIn(
                    "TASK [Remove the old T3 Code Debian package]",
                    error.exception.stdout,
                )
                self.assertFalse(
                    (self.home / ".local/share/t3code/t3code.AppImage").exists()
                )

    def test_t3code_policy_load_failure_stops_removal_and_retries(self):
        path = "/repos/pingdotgg/t3code/releases?per_page=100"
        releases = {
            path: [self.nightly_release("0.0.10-nightly.1", "2026-04-01T00:00:00Z")]
        }
        tasks = self.application_tasks(releases)
        block = next(
            entry["block"]
            for entry in tasks
            if entry["name"] == "Install latest T3 Code nightly"
        )
        load = next(
            task
            for task in block
            if task["name"] == "Load the T3 Code AppImage sandbox policy"
        )
        remove = next(
            task
            for task in self.tasks("devbox-apps.yml")[-1]["block"]
            if task["name"] == "Remove the old T3 Code Debian package"
        )
        self.assertEqual(
            remove["ansible.builtin.apt"], {"name": "t3code", "state": "absent"}
        )
        argv = load["ansible.builtin.command"]["argv"]
        load["ansible.builtin.command"]["argv"] = ["/bin/false"]
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play(tasks, tags="t3code")
        self.assertIn(
            "TASK [Load the T3 Code AppImage sandbox policy]", error.exception.stdout
        )
        self.assertNotIn(
            "TASK [Remove the old T3 Code Debian package]", error.exception.stdout
        )
        self.assertTrue((self.root / "t3code-apparmor").exists())
        load["ansible.builtin.command"]["argv"] = argv
        self.play(tasks, tags="t3code")
        load["ansible.builtin.command"]["argv"] = ["/bin/false"]
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play(tasks, tags="t3code")
        self.assertNotIn(
            "TASK [Remove the old T3 Code Debian package]", error.exception.stdout
        )
        load["ansible.builtin.command"]["argv"] = argv
        self.assert_no_changes(self.play(tasks, tags="t3code"))

    def test_nightly_selection_fails_without_falling_back_to_stable_or_older_builds(
        self,
    ):
        path = "/repos/pingdotgg/t3code/releases?per_page=100"
        older = self.nightly_release("0.0.10-nightly.1", "2026-04-01T00:00:00Z")
        newer = self.nightly_release("0.0.10-nightly.2", "2026-04-02T00:00:00Z")
        newer["assets"] = []
        releases = {path: [older, newer]}
        tasks = self.application_tasks(releases)
        for candidates, message in [
            ([older, newer], "newest T3 Code nightly has no unique x86_64"),
            (
                [self.nightly_release("0.0.12", "2026-04-03T00:00:00Z")],
                "No published T3 Code nightly",
            ),
        ]:
            with self.subTest(message=message):
                releases[path] = candidates
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, tags="t3code")
                self.assertIn(message, error.exception.stdout)
                self.assertNotIn(
                    "TASK [Download or update T3 Code AppImage]", error.exception.stdout
                )

    def test_clipboard_utilities_install_without_querying_application_releases(self):
        tasks = self.application_tasks({})
        for check in [False, True]:
            with self.subTest(check=check):
                output = self.play(tasks, check=check, tags="clipboard")
                self.assertIn("wl-clipboard", output)
                self.assertNotIn("TASK [Query latest Ghostty Ubuntu release]", output)
                self.assert_no_changes(output)

    def test_ghostty_selection_requires_the_target_ubuntu_and_architecture(self):
        tasks = self.application_tasks(
            {
                "/repos/mkasberg/ghostty-ubuntu/releases/latest": {
                    "assets": [{"name": "ghostty_1.3.1_amd64_24.04.deb"}]
                }
            }
        )
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play(tasks, tags="ghostty")
        self.assertIn("no unique Ubuntu 26.04 amd64 package", error.exception.stdout)
        self.assertNotIn("TASK [Install or update Ghostty]", error.exception.stdout)

    def test_helium_install_is_executable_idempotent_and_tracks_latest_release(self):
        path = "/repos/imputnet/helium-linux/releases/latest"
        def appimage(version):
            return (
                '#!/bin/sh\n'
                'set -eu\n'
                'test "$1" = --appimage-extract\n'
                'test "$2" = helium.png\n'
                'mkdir -p squashfs-root\n'
                f"printf 'helium-icon-{version}' > squashfs-root/helium.png\n"
            ).encode()

        image = appimage("v1")
        releases = {path: {"assets": []}, "/helium.AppImage": image}
        tasks = self.application_tasks(releases)
        asset = {
            "name": "helium-0.10.0-x86_64.AppImage",
            "browser_download_url": f"{self.application_url}/helium.AppImage",
            "digest": f"sha256:{hashlib.sha256(image).hexdigest()}",
        }
        releases[path]["assets"] = [
            {"name": "helium-0.10.0-arm64.AppImage"},
            {"name": "helium-0.10.0-x86_64.AppImage.zsync"},
            asset,
        ]
        installed = self.root / "opt/helium/helium.AppImage"
        self.play(tasks, check=True, tags="helium")
        self.assertFalse(installed.exists())
        self.play(tasks, tags="helium")
        self.assertEqual(installed.read_bytes(), image)
        self.assertEqual(installed.stat().st_mode & 0o777, 0o755)
        launcher = self.root / "usr/local/bin/helium"
        self.assertFalse(launcher.is_symlink())
        self.assertIn(
            f'exec {installed} --password-store=basic "$@"', launcher.read_text()
        )
        self.assertEqual(launcher.stat().st_mode & 0o777, 0o755)
        desktop = (
            self.root / "usr/local/share/applications/helium.desktop"
        ).read_text()
        self.assertIn(f"Exec={self.root}/usr/local/bin/helium %U", desktop)
        icon = self.root / "usr/local/share/pixmaps/helium.png"
        self.assertIn(f"Icon={icon}", desktop)
        self.assertEqual(icon.read_bytes(), b"helium-icon-v1")
        self.assertEqual(icon.stat().st_mode & 0o777, 0o644)
        self.assertNotIn("--no-sandbox", desktop)
        self.assert_no_changes(self.play(tasks, tags="helium"))
        self.assert_no_changes(self.play(tasks, check=True, tags="helium"))
        icon.unlink()
        self.play(tasks, check=True, tags="helium")
        self.assertFalse(icon.exists())
        self.play(tasks, tags="helium")
        self.assertEqual(icon.read_bytes(), b"helium-icon-v1")
        extracted_icon = installed.parent / "squashfs-root/helium.png"
        extracted_icon.unlink()
        self.play(tasks, check=True, tags="helium")
        self.assertFalse(extracted_icon.exists())
        self.play(tasks, tags="helium")
        self.assertEqual(extracted_icon.read_bytes(), b"helium-icon-v1")
        image = appimage("v2")
        releases["/helium.AppImage"] = image
        asset["name"] = "helium-0.11.0-x86_64.AppImage"
        asset["digest"] = f"sha256:{hashlib.sha256(image).hexdigest()}"
        self.play(tasks, check=True, tags="helium")
        self.assertEqual(installed.read_bytes(), appimage("v1"))
        self.assertEqual(icon.read_bytes(), b"helium-icon-v1")
        self.play(tasks, tags="helium")
        self.assertEqual(installed.read_bytes(), image)
        self.assertEqual(icon.read_bytes(), b"helium-icon-v2")
        self.assert_no_changes(self.play(tasks, tags="helium"))
        self.assert_no_changes(self.play(tasks, check=True, tags="helium"))

    def test_helium_rejects_missing_architecture_and_checksum(self):
        path = "/repos/imputnet/helium-linux/releases/latest"
        releases = {path: {"assets": []}}
        tasks = self.application_tasks(releases)
        for assets, message in [
            ([{"name": "helium-0.10.0-arm64.AppImage"}], "no unique x86_64 AppImage"),
            ([{"name": "helium-0.10.0-x86_64.AppImage"}], "missing its SHA-256"),
        ]:
            with self.subTest(message=message):
                releases[path]["assets"] = assets
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, tags="helium")
                self.assertIn(message, error.exception.stdout)
                self.assertFalse((self.root / "opt/helium").exists())

    def test_vicinae_install_is_verified_idempotent_and_configures_uinput(self):
        path = "/repos/vicinaehq/vicinae/releases/latest"

        def appimage(version):
            return (
                "#!/bin/sh\n"
                "set -eu\n"
                'test "$1" = --appimage-extract\n'
                "mkdir -p squashfs-root/usr/bin squashfs-root/usr/libexec/vicinae "
                "squashfs-root/usr/share/vicinae/themes squashfs-root/usr/share/applications "
                "squashfs-root/usr/share/icons/hicolor/512x512/apps\n"
                f"printf '#!/bin/sh\\necho vicinae-{version}\\n' > squashfs-root/usr/bin/vicinae\n"
                "chmod 755 squashfs-root/usr/bin/vicinae\n"
                "printf '#!/bin/sh\\n' > squashfs-root/usr/libexec/vicinae/vicinae-input-server\n"
                "chmod 755 squashfs-root/usr/libexec/vicinae/vicinae-input-server\n"
                f"printf 'theme-{version}' > squashfs-root/usr/share/vicinae/themes/dark.json\n"
                "printf '[Desktop Entry]\\nName=Vicinae\\n' > squashfs-root/usr/share/applications/vicinae.desktop\n"
                f"printf 'icon-{version}' > squashfs-root/usr/share/icons/hicolor/512x512/apps/vicinae.png\n"
            ).encode()

        bin_dir = self.root / "fake-cap-bin"
        bin_dir.mkdir()
        cap_state = self.root / "cap-state"
        getcap = bin_dir / "getcap"
        getcap.write_text(f'#!/bin/sh\ncat "{cap_state}" 2>/dev/null || true\n')
        getcap.chmod(0o755)
        setcap = bin_dir / "setcap"
        setcap.write_text(
            f'#!/bin/sh\nset -eu\nprintf "%s %s\\n" "$2" "$1" > "{cap_state}"\n'
        )
        setcap.chmod(0o755)
        self.env["PATH"] = f"{bin_dir}:{self.env['PATH']}"

        image = appimage("0.31.2")
        releases = {path: {"assets": []}, "/Vicinae-x86_64.AppImage": image}
        tasks = self.application_tasks(releases)
        asset = {
            "name": "Vicinae-x86_64.AppImage",
            "browser_download_url": f"{self.application_url}/Vicinae-x86_64.AppImage",
            "digest": f"sha256:{hashlib.sha256(image).hexdigest()}",
        }
        releases[path]["assets"] = [
            {"name": "Vicinae-aarch64.AppImage"},
            asset,
        ]
        variables = {
            "ansible_facts": {"user_dir": str(self.home), "user_id": "devbox-test"}
        }
        installed = self.root / "opt/vicinae/Vicinae-x86_64.AppImage"
        self.play(tasks, variables, check=True, tags="vicinae")
        self.assertFalse(installed.exists())
        self.play(tasks, variables, tags="vicinae")
        self.assertEqual(installed.read_bytes(), image)
        link = self.root / "usr/local/bin/vicinae"
        self.assertTrue(link.is_symlink())
        self.assertEqual(
            subprocess.check_output([str(link)], text=True).strip(), "vicinae-0.31.2"
        )
        self.assertIn("cap_dac_override=ep", cap_state.read_text())
        self.assertEqual((self.root / "uinput-module.conf").read_text(), "uinput\n")
        self.assertEqual(
            (self.root / "99-uinput.rules").read_text(),
            'KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"\n',
        )
        self.assert_no_changes(self.play(tasks, variables, tags="vicinae"))
        self.assert_no_changes(self.play(tasks, variables, check=True, tags="vicinae"))

    def test_vicinae_rejects_missing_architecture_and_checksum(self):
        path = "/repos/vicinaehq/vicinae/releases/latest"
        releases = {path: {"assets": []}}
        tasks = self.application_tasks(releases)
        for assets, message in [
            ([{"name": "Vicinae-aarch64.AppImage"}], "no unique x86_64 AppImage"),
            ([{"name": "Vicinae-x86_64.AppImage"}], "missing its SHA-256"),
        ]:
            with self.subTest(message=message):
                releases[path]["assets"] = assets
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, tags="vicinae")
                self.assertIn(message, error.exception.stdout)
                self.assertFalse((self.root / "opt/vicinae").exists())

    def test_chrome_is_available_without_the_virtual_desktop(self):
        tasks = self.application_tasks({})
        expected = (
            "https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb"
        )
        self.assertIn(expected, self.play(tasks, tags="chrome"))
        self.assertIn(expected, self.play(tasks, tags="devbox-desktop"))
        self.assertNotIn(
            "ansible.builtin.apt:\\n    deb:",
            (REPO / "tasks/devbox-desktop.yml").read_text(),
        )

    def test_keyring_launchers_preserve_arguments_and_replace_the_helium_symlink(self):
        tasks = self.application_tasks({})
        helium = self.root / "opt/helium/helium.AppImage"
        helium.parent.mkdir(parents=True)
        binary = (
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "print(json.dumps(sys.argv[1:]))\n"
            "sys.exit(int(os.environ.get('TEST_BROWSER_EXIT', '0')))\n"
        )
        chrome = self.root / "chrome"
        for path in [chrome, helium]:
            path.write_text(binary)
            path.chmod(0o755)
        helium_launcher = self.root / "usr/local/bin/helium"
        helium_launcher.parent.mkdir(parents=True)
        helium_launcher.symlink_to(helium)

        output = self.play(tasks, tags="keyring")
        self.assertNotIn("TASK [Query latest Helium Linux release]", output)
        self.assertNotIn("TASK [Install or update Google Chrome stable]", output)
        self.assertFalse(helium_launcher.is_symlink())
        self.assertEqual(helium.read_text(), binary)
        self.assert_no_changes(self.play(tasks, tags="keyring"))
        self.assert_no_changes(self.play(tasks, tags="keyring", check=True))

        arguments = ["--incognito", "https://example.com/a path?x=1&y=2"]
        for name in ["google-chrome", "helium"]:
            with self.subTest(browser=name):
                result = subprocess.run(
                    [str(self.root / "usr/local/bin" / name), *arguments],
                    env={**self.env, "TEST_BROWSER_EXIT": "23"},
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 23, result.stderr)
                self.assertEqual(
                    json.loads(result.stdout), ["--password-store=basic", *arguments]
                )

        desktop = (
            self.root / "usr/local/share/applications/google-chrome.desktop"
        ).read_text()
        commands = [line for line in desktop.splitlines() if line.startswith("Exec=")]
        self.assertEqual(len(commands), 3)
        self.assertTrue(
            all(
                f"Exec={self.root}/usr/local/bin/google-chrome" in line
                for line in commands
            )
        )

    def test_obsidian_verifies_the_selected_package_before_installation(self):
        path = "/repos/obsidianmd/obsidian-releases/releases/latest"
        package = b"obsidian-package-fixture"
        asset = {
            "name": "obsidian_1.14.4_amd64.deb",
            "browser_download_url": "",
            "digest": f"sha256:{hashlib.sha256(package).hexdigest()}",
        }
        releases = {path: {"assets": [asset]}, "/obsidian.deb": package}
        tasks = self.application_tasks(releases)
        asset["browser_download_url"] = f"{self.application_url}/obsidian.deb"
        cache = self.home / ".cache/ansible/obsidian/obsidian-amd64.deb"
        self.play(tasks, tags="obsidian")
        self.assertEqual(cache.read_bytes(), package)
        self.assert_no_changes(self.play(tasks, tags="obsidian"))

        releases["/obsidian.deb"] = b"tampered-package-fixture"
        cache.unlink()
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.play(tasks, tags="obsidian")
        self.assertNotIn("TASK [Install or update Obsidian]", error.exception.stdout)
        self.assertFalse(cache.exists())

    def test_obsidian_rejects_missing_architecture_and_checksum(self):
        path = "/repos/obsidianmd/obsidian-releases/releases/latest"
        releases = {path: {"assets": []}}
        tasks = self.application_tasks(releases)
        for assets, message in [
            ([{"name": "obsidian_1.14.4_arm64.deb"}], "no unique amd64"),
            ([{"name": "obsidian_1.14.4_amd64.deb"}], "missing its SHA-256"),
        ]:
            with self.subTest(message=message):
                releases[path]["assets"] = assets
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.play(tasks, tags="obsidian")
                self.assertIn(message, error.exception.stdout)
                self.assertNotIn("TASK [Install or update Obsidian]", error.exception.stdout)

    def test_hokum_tag_selects_only_notification_setup(self):
        expected = [
            "Query the latest Hokum release manifest",
            "Read the installed Hokum package",
            "Create the Hokum download directory",
            "Download the Hokum Debian package",
            "Install Hokum",
            "Stop a running SwayNotificationCenter",
            "Restore SwayNotificationCenter's activation file",
            "Remove SwayNotificationCenter",
            "Keep Hokum out of GNOME sessions",
        ]
        env = {
            **self.env,
            "ANSIBLE_COLLECTIONS_PATH": os.environ.get(
                "ANSIBLE_COLLECTIONS_PATH",
                f"{Path.home() / '.ansible/collections'}:/usr/share/ansible/collections",
            ),
        }
        for tags in ["hokum", "hyprland", "devbox-apps"]:
            with self.subTest(tags=tags):
                result = subprocess.run(
                    [
                        "ansible-playbook",
                        str(REPO / "local-devbox.yml"),
                        "--list-tasks",
                        "--tags",
                        tags,
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                selected = [
                    line.strip().split("\tTAGS:", 1)[0].rstrip()
                    for line in result.stdout.splitlines()
                    if "\tTAGS:" in line and not line.lstrip().startswith("play #")
                ]
                if tags == "hokum":
                    self.assertEqual(
                        selected,
                        [
                            "Require native Ubuntu Desktop 26.04 on x86_64 as a regular user",
                            *expected,
                        ],
                    )
                else:
                    self.assertEqual(
                        [name for name in selected if name in expected], expected
                    )

    def test_hokum_is_the_only_notification_daemon(self):
        apps = (REPO / "tasks/devbox-apps.yml").read_text()
        hyprland = next(
            entry for entry in self.tasks("devbox-apps.yml") if entry["name"] == "Install Hyprland session"
        )
        blocks = {}
        pending = list(hyprland["block"])
        while pending:
            task = pending.pop()
            blocks[task["name"]] = task
            pending.extend(task.get("block", []))

        packages = blocks["Install Hyprland and its desktop utilities"]["ansible.builtin.apt"]["name"]
        self.assertNotIn("sway-notification-center", packages)

        manifest = blocks["Query the latest Hokum release manifest"]["ansible.builtin.uri"]
        self.assertEqual(manifest["url"], "https://anoma.ly/release/hokum/desktop/stable.json")
        download = blocks["Download the Hokum Debian package"]["ansible.builtin.get_url"]
        self.assertIn("'linux-x64-deb'].url", download["url"])
        self.assertIn("'linux-x64-deb'].sha256", download["checksum"])
        self.assertEqual(
            blocks["Install or update Hokum"]["when"],
            "devbox_hokum_installed.rc != 0 or devbox_hokum_installed.stdout != "
            "'install ok installed ' ~ devbox_hokum_manifest.json.release.version ~ '-1'",
        )
        self.assertIn(
            "${Status} ${Version}",
            blocks["Read the installed Hokum package"]["ansible.builtin.command"],
        )

        divert = blocks["Restore SwayNotificationCenter's activation file"][
            "community.general.dpkg_divert"
        ]
        self.assertEqual(
            divert["path"], "/usr/share/dbus-1/services/org.erikreider.swaync.service"
        )
        self.assertEqual(divert["state"], "absent")
        removal = blocks["Remove SwayNotificationCenter"]["ansible.builtin.apt"]
        self.assertEqual(removal["name"], "sway-notification-center")
        self.assertEqual(removal["state"], "absent")

        disabled = blocks["Keep Hyprland session services out of GNOME sessions"]["loop"]
        self.assertNotIn("swaync.service", disabled)
        self.assertNotIn("systemctl --user enable", apps)
        hokum_unit = blocks["Keep Hokum out of GNOME sessions"]
        self.assertEqual(hokum_unit["ansible.builtin.systemd_service"]["name"], "hokum.service")
        self.assertFalse(hokum_unit["ansible.builtin.systemd_service"]["enabled"])
        self.assertEqual(
            hokum_unit["when"], "not ansible_check_mode or devbox_hokum_installed.rc == 0"
        )
        names = [task["name"] for task in hyprland["block"]]
        self.assertLess(
            names.index("Stop a running SwayNotificationCenter"),
            names.index("Restore SwayNotificationCenter's activation file"),
        )
        self.assertLess(
            names.index("Restore SwayNotificationCenter's activation file"),
            names.index("Remove SwayNotificationCenter"),
        )
        stop = blocks["Stop a running SwayNotificationCenter"]["ansible.builtin.command"]
        self.assertEqual(stop, "pkill -x swaync")
        self.assertLess(
            names.index("Install or update Hokum"),
            names.index("Keep Hokum out of GNOME sessions"),
        )

        session = (REPO / "dotfiles/hyprland/.config/hypr/hyprland.conf").read_text()
        self.assertIn("exec-once = systemctl --user start hokum.service", session)
        self.assertIn("exec-shutdown = systemctl --user stop hokum.service", session)
        self.assertNotIn("exec-once = swaync\n", session)

        waybar = (REPO / "dotfiles/hyprland/.config/waybar/config.jsonc").read_text()
        self.assertNotIn("swaync-client", waybar)
        self.assertIn("python3 ~/.config/waybar/notifications.py", waybar)
        self.assertIn('"on-click": "~/.config/hypr/notification-history show"', waybar)
        self.assertIn('"on-click-middle": "hokum"', waybar)
        self.assertFalse((REPO / "dotfiles/hyprland/.config/swaync").exists())

    def test_notification_history_runs_with_the_hyprland_session(self):
        session = (REPO / "dotfiles/hyprland/.config/hypr/hyprland.conf").read_text()
        self.assertIn("exec-once = systemctl --user start hokum-history.service", session)
        self.assertIn("exec-shutdown = systemctl --user stop hokum-history.service", session)

        unit = (
            REPO / "dotfiles/hyprland/.config/systemd/user/hokum-history.service"
        ).read_text()
        self.assertIn("ExecStart=%h/.config/hypr/notification-history record", unit)
        self.assertNotIn("[Install]", unit)
        self.assertTrue(
            (REPO / "dotfiles/hyprland/.config/hypr/notification-history").stat().st_mode
            & 0o111
        )

    def test_profile_preserves_shared_setup_and_excludes_wsl(self):
        play = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        imports = [t["ansible.builtin.import_tasks"] for t in play["tasks"]]
        for required in [
            "dotfiles",
            "docker-setup",
            "browser-skill-setup",
            "mise-tools-setup",
            "ai-tools",
            "devbox-apps",
        ]:
            self.assertEqual(imports.count(f"tasks/{required}.yml"), 1)
        for excluded in ["win32yank-setup", "cuda-wsl-setup", "openssh-wsl-setup"]:
            self.assertNotIn(f"tasks/{excluded}.yml", imports)
        apps = next(
            t
            for t in play["tasks"]
            if t["ansible.builtin.import_tasks"] == "tasks/devbox-apps.yml"
        )
        self.assertIn("devbox", apps["tags"])
        self.assertIn("devbox-apps", apps["tags"])
        self.assertNotIn("never", apps["tags"])
        bsk_tasks = (REPO / "tasks/browser-skill-setup.yml").read_text()
        self.assertNotIn("install-skill", bsk_tasks)
        docker_tasks = self.tasks("docker-setup.yml")
        legacy = next(t for t in docker_tasks if "iptables" in t["name"])
        self.assertIn("'microsoft' in", legacy["when"])

    def test_gdm_autologin_preserves_existing_settings(self):
        config = self.root / "custom.conf"
        stock = (
            "[daemon]\n"
            "# Enabling automatic login\n"
            "#  AutomaticLoginEnable = true\n"
            "#  AutomaticLogin = user1\n"
            "\n"
            "[security]\n"
            "\n"
            "[debug]\n"
            "#Enable=true\n"
        )
        config.write_text(stock)
        task = self.tasks("devbox-session.yml")[0]
        del task["become"]
        task["ansible.builtin.lineinfile"]["path"] = str(config)
        variables = {"ansible_facts": {"user_id": "dev"}}
        self.play([task], variables, check=True)
        self.assertEqual(config.read_text(), stock)
        self.play([task], variables)
        lines = config.read_text().splitlines()
        daemon = lines[: lines.index("[security]")]
        self.assertIn("AutomaticLoginEnable=true", daemon)
        self.assertIn("AutomaticLogin=dev", daemon)
        self.assertIn("#Enable=true", lines)
        self.assert_no_changes(self.play([task], variables))

    def test_provisioning_switches_to_hyprland_and_removes_the_duplicate_session(self):
        set_session, remove_old_entry = self.tasks("devbox-session.yml")[-2:]
        del set_session["become"], remove_old_entry["become"]
        old_entry = self.root / "devbox-hyprland.desktop"
        remove_old_entry["ansible.builtin.file"]["path"] = str(old_entry)
        calls = self.home / "session-updates"
        busctl = self.root / "busctl"
        busctl.write_text(
            '#!/bin/sh\nprintf "%s %s %s\\n" "$5" "$6" "$7" >> "$HOME/session-updates"\n'
        )
        busctl.chmod(0o755)
        set_session["ansible.builtin.command"]["argv"][0] = str(busctl)

        set_hyprland = "SetSession s hyprland"
        set_wayland = "SetSessionType s wayland"
        for session, session_type, expected in [
            ("", "", [set_hyprland, set_wayland]),
            ("gnome", "x11", [set_hyprland, set_wayland]),
            ("devbox-hyprland", "wayland", [set_hyprland]),
            ("hyprland", "x11", [set_wayland]),
            ("hyprland", "wayland", []),
        ]:
            with self.subTest(session=session, session_type=session_type):
                if session == "devbox-hyprland":
                    old_entry.touch()
                calls.write_text("")
                output = self.play(
                    [set_session, remove_old_entry],
                    {
                        "ansible_facts": {"user_uid": 1000},
                        "devbox_saved_session": {
                            "stdout_lines": [f's "{session}"', f's "{session_type}"'],
                        },
                    },
                )
                self.assertEqual(calls.read_text().splitlines(), expected)
                self.assertFalse(old_entry.exists())
                if not expected:
                    self.assert_no_changes(output)

        old_entry.touch()
        set_session["ansible.builtin.command"]["argv"][0] = "/bin/false"
        with self.assertRaises(subprocess.CalledProcessError):
            self.play(
                [set_session, remove_old_entry],
                {
                    "ansible_facts": {"user_uid": 1000},
                    "devbox_saved_session": {
                        "stdout_lines": ['s "devbox-hyprland"', 's "wayland"'],
                    },
                },
            )
        self.assertTrue(old_entry.exists())

    def test_virtual_display_exposes_only_a_private_socket(self):
        script = (REPO / "files/devbox/start-display").read_text()
        self.assertIn("-rfbport -1", script)
        self.assertIn("-rfbunixmode 0600", script)
        self.assertIn("-nolisten tcp", script)
        self.assertIn("-MaxDisconnectionTime 0", script)
        unit = (REPO / "templates/devbox/devbox-display.service.j2").read_text()
        self.assertIn("RuntimeDirectoryMode=0700", unit)
        for path in (REPO / "templates/devbox").glob("*.service.j2"):
            self.assertIn("Restart=always", path.read_text())
            self.assertIn("WantedBy=default.target", path.read_text())
        chrome = (REPO / "templates/devbox/devbox-chrome.service.j2").read_text()
        self.assertNotIn("--no-sandbox", chrome)
        self.assertIn("--user-data-dir=%h/.local/share/devbox/chrome", chrome)

    def test_pi_osc52_gate_exports_only_inside_herdr(self):
        tasks = self.tasks("devbox-pi-clipboard.yml")
        zshenv = self.home / ".zshenv"
        existing = "# existing content\n"
        zshenv.write_text(existing)

        self.play(tasks, check=True)
        self.assertEqual(zshenv.read_text(), existing)

        self.play(tasks)
        self.assertIn(existing, zshenv.read_text())
        self.assertIn("PI_CLIPBOARD_OSC52=1", zshenv.read_text())
        self.assert_no_changes(self.play(tasks))

        def child_env(**env):
            base = {
                key: value
                for key, value in os.environ.items()
                if key not in {"HERDR_ENV", "PI_CLIPBOARD_OSC52", "ZDOTDIR"}
            }
            # Read the value from a child that does not source zsh startup files,
            # so a plain assignment without `export` fails the test.
            result = subprocess.run(
                ["zsh", "-c", 'sh -c \'echo "${PI_CLIPBOARD_OSC52:-unset}"\''],
                env={**base, "HOME": str(self.home), **env},
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()

        self.assertEqual(child_env(HERDR_ENV="1"), "1")
        self.assertEqual(child_env(HERDR_ENV=""), "unset")
        self.assertEqual(child_env(), "unset")

    def test_herdr_server_unit_strips_ssh_env_and_respects_external_server(self):
        play = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        imports = [t["ansible.builtin.import_tasks"] for t in play["tasks"]]
        self.assertIn("tasks/devbox-herdr-server.yml", imports)
        self.assertGreater(
            imports.index("tasks/devbox-herdr-server.yml"),
            imports.index("tasks/herdr-plugins.yml"),
        )

        (self.root / "templates").symlink_to(REPO / "templates")
        commands = self.root / "bin"
        commands.mkdir()
        herdr_bin = self.home / ".local/bin/herdr"
        herdr_bin.parent.mkdir(parents=True)
        state_file = self.root / "service-state"
        enabled_file = self.root / "service-enabled"
        herdr_status_file = self.root / "herdr-status"
        calls_file = self.root / "systemctl-calls"
        linger_marker = self.root / "linger-enabled"

        herdr_bin.write_text(
            "#!/bin/sh\nset -eu\n"
            'test "$*" = "--session main status server"\n'
            f'cat "{herdr_status_file}"\n'
        )
        herdr_bin.chmod(0o755)

        loginctl = commands / "loginctl"
        loginctl.write_text(
            f'#!/bin/sh\nset -eu\nprintf "%s\\n" "$*" > "{linger_marker}"\n'
        )
        loginctl.chmod(0o755)

        systemctl = commands / "systemctl"
        systemctl.write_text(
            "#!/bin/sh\nset -eu\n"
            f'printf "%s\\n" "$*" >> "{calls_file}"\n'
            'if [ "$1" = "--user" ]; then shift; fi\n'
            'case "$1" in\n'
            "  show)\n"
            '    if [ "${4:-}" = "--value" ]; then\n'
            f'      cat "{state_file}"\n'
            "    else\n"
            f'      state=$(cat "{state_file}")\n'
            f'      enabled=$(cat "{enabled_file}")\n'
            '      printf "LoadState=loaded\\nActiveState=%s\\nUnitFileState=%s\\n" "$state" "$enabled"\n'
            "    fi\n"
            "    ;;\n"
            "  is-enabled)\n"
            f'    enabled=$(cat "{enabled_file}")\n'
            '    printf "%s\\n" "$enabled"\n'
            '    [ "$enabled" = "enabled" ]\n'
            "    ;;\n"
            "  enable)\n"
            f'    printf "enabled\\n" > "{enabled_file}"\n'
            "    ;;\n"
            "  start)\n"
            f'    printf "active\\n" > "{state_file}"\n'
            "    ;;\n"
            "  daemon-reload)\n"
            "    ;;\n"
            "  *)\n"
            '    echo "unexpected systemctl args: $*" >&2\n'
            "    exit 1\n"
            "    ;;\n"
            "esac\n"
        )
        systemctl.chmod(0o755)
        self.env["PATH"] = f"{commands}:{self.env['PATH']}"

        tasks = self.tasks("devbox-herdr-server.yml")
        for task in tasks[0]["block"]:
            task.pop("become", None)
            if task["name"] == "Enable user lingering so Herdr starts at boot":
                task["ansible.builtin.command"]["creates"] = str(linger_marker)

        variables = {
            "ansible_facts": {
                "user_dir": str(self.home),
                "user_id": "devbox-test",
                "user_uid": os.getuid(),
            },
        }

        state_file.write_text("inactive\n")
        enabled_file.write_text("disabled\n")
        herdr_status_file.write_text("status: running\n")

        self.play(tasks, variables, check=True)
        unit_file = self.home / ".config/systemd/user/herdr.service"
        self.assertFalse(unit_file.exists())

        self.play(tasks, variables)
        unit_text = unit_file.read_text()
        self.assertIn("UnsetEnvironment=SSH_CLIENT SSH_CONNECTION SSH_TTY", unit_text)
        self.assertIn("ExecStart=%h/.local/bin/herdr --session main server", unit_text)
        self.assertIn("KillMode=mixed", unit_text)
        self.assertTrue(linger_marker.exists())
        self.assertEqual(enabled_file.read_text().strip(), "enabled")
        self.assertEqual(state_file.read_text().strip(), "inactive")
        self.assertNotIn("start herdr.service", calls_file.read_text())

        calls_file.unlink()
        herdr_status_file.write_text("status: not running\n")
        self.play(tasks, variables)
        self.assertEqual(state_file.read_text().strip(), "active")
        self.assertIn("start herdr.service", calls_file.read_text())

        self.assert_no_changes(self.play(tasks, variables))

    def test_rex_server_configures_repo_pin_drop_ins_and_tailscale_serve(self):
        play = yaml.safe_load((REPO / "local-devbox.yml").read_text())[0]
        imports = [t["ansible.builtin.import_tasks"] for t in play["tasks"]]
        self.assertIn("tasks/devbox-rex-server.yml", imports)
        self.assertGreater(
            imports.index("tasks/devbox-rex-server.yml"),
            imports.index("tasks/dotfiles.yml"),
        )
        self.assertGreater(
            imports.index("tasks/devbox-rex-server.yml"),
            imports.index("tasks/tailscale-setup.yml"),
        )
        rex_import = next(
            t for t in play["tasks"]
            if t.get("ansible.builtin.import_tasks") == "tasks/devbox-rex-server.yml"
        )
        for tag in ("devbox", "install", "devbox-recovery", "rex", "rex-server"):
            self.assertIn(tag, rex_import["tags"])

        commands = self.root / "bin"
        commands.mkdir()
        keyrings_dir = self.root / "usr/share/keyrings"
        sources_dir = self.root / "etc/apt/sources.list.d"
        prefs_dir = self.root / "etc/apt/preferences.d"
        sources_dir.mkdir(parents=True)
        prefs_dir.mkdir(parents=True)

        key_file = keyrings_dir / "rex-archive-keyring.gpg"
        sources_file = sources_dir / "rex.sources"
        prefs_file = prefs_dir / "rex"
        linger_marker = self.root / "linger-enabled"
        systemctl_calls = self.root / "systemctl-calls"
        socket_state = self.root / "rex-socket-state"
        socket_enabled = self.root / "rex-socket-enabled"
        service_state = self.root / "rex-service-state"
        ts_status_file = self.root / "tailscale-status.json"
        ts_serve_file = self.root / "tailscale-serve.json"
        ts_serve_calls = self.root / "tailscale-serve-calls"

        loginctl = commands / "loginctl"
        loginctl.write_text(
            f'#!/bin/sh\nset -eu\nprintf "%s\\n" "$*" > "{linger_marker}"\n'
        )
        loginctl.chmod(0o755)

        systemctl = commands / "systemctl"
        systemctl.write_text(
            "#!/bin/sh\nset -eu\n"
            f'printf "%s\\n" "$*" >> "{systemctl_calls}"\n'
            'if [ "$1" = "--user" ]; then shift; fi\n'
            'cmd="$1"; shift\n'
            'case "$cmd" in\n'
            "  show)\n"
            '    unit="$1"\n'
            '    if [ "$unit" = "rex.socket" ]; then\n'
            f'      state=$(cat "{socket_state}")\n'
            f'      enabled=$(cat "{socket_enabled}")\n'
            "    else\n"
            f'      state=$(cat "{service_state}")\n'
            '      enabled="disabled"\n'
            "    fi\n"
            '    printf "LoadState=loaded\\nActiveState=%s\\nUnitFileState=%s\\n" "$state" "$enabled"\n'
            "    ;;\n"
            "  is-enabled)\n"
            f'    enabled=$(cat "{socket_enabled}")\n'
            '    printf "%s\\n" "$enabled"\n'
            '    [ "$enabled" = "enabled" ]\n'
            "    ;;\n"
            "  enable)\n"
            f'    printf "enabled\\n" > "{socket_enabled}"\n'
            "    ;;\n"
            "  start)\n"
            '    for unit in "$@"; do\n'
            '      if [ "$unit" = "rex.socket" ]; then\n'
            f'        printf "active\\n" > "{socket_state}"\n'
            "      else\n"
            f'        printf "active\\n" > "{service_state}"\n'
            "      fi\n"
            "    done\n"
            "    ;;\n"
            "  stop)\n"
            f'    printf "inactive\\n" > "{socket_state}"\n'
            f'    printf "inactive\\n" > "{service_state}"\n'
            "    ;;\n"
            "  daemon-reload)\n"
            "    ;;\n"
            "  *)\n"
            '    echo "unexpected systemctl args: $cmd $*" >&2\n'
            "    exit 1\n"
            "    ;;\n"
            "esac\n"
        )
        systemctl.chmod(0o755)

        uid = os.getuid()
        expected_socket = f"/run/user/{uid}/rex/serve.sock"
        tailscale = commands / "tailscale"
        tailscale.write_text(
            "#!/bin/sh\nset -eu\n"
            'if [ "$1" = "status" ] && [ "${2:-}" = "--json" ]; then\n'
            f'  cat "{ts_status_file}"\n'
            "  exit 0\n"
            "fi\n"
            'if [ "$1" = "serve" ] && [ "${2:-}" = "status" ] && [ "${3:-}" = "--json" ]; then\n'
            f'  cat "{ts_serve_file}"\n'
            "  exit 0\n"
            "fi\n"
            'if [ "$1" = "serve" ]; then\n'
            f'  printf "%s\\n" "$*" >> "{ts_serve_calls}"\n'
            f'  cat > "{ts_serve_file}" <<\'JSON\'\n'
            f'{{"TCP":{{"7297":{{"HTTPS":true}}}},"Web":{{"en.example.ts.net:7297":{{"Handlers":{{"/":{{"Proxy":"unix:{expected_socket}"}}}}}}}}}}\n'
            "JSON\n"
            "  exit 0\n"
            "fi\n"
            'echo "unexpected tailscale args: $*" >&2\n'
            "exit 1\n"
        )
        tailscale.chmod(0o755)
        self.env["PATH"] = f"{commands}:{self.env['PATH']}"

        tasks = self.tasks("devbox-rex-server.yml")
        block = []
        for task in tasks[0]["block"]:
            task.pop("become", None)
            if "ansible.builtin.get_url" in task:
                task["ansible.builtin.copy"] = {
                    "dest": str(key_file),
                    "mode": "0644",
                    "force": False,
                    "content": "keyring-fixture\n",
                }
                del task["ansible.builtin.get_url"]
            elif "ansible.builtin.apt" in task:
                self.assertEqual(task["ansible.builtin.apt"]["name"], "rex")
                self.assertEqual(task["ansible.builtin.apt"]["state"], "latest")
                self.assertTrue(task["ansible.builtin.apt"]["allow_downgrade"])
                continue
            elif task["name"] == "Create the apt keyring directory for Rex":
                task["ansible.builtin.file"]["path"] = str(keyrings_dir)
            elif task["name"] == "Configure the official Rex apt repository":
                task["ansible.builtin.copy"]["dest"] = str(sources_file)
            elif task["name"] == "Pin the Superlogical rex package above Ubuntu's unrelated rex package":
                task["ansible.builtin.copy"]["dest"] = str(prefs_file)
            elif task["name"] == "Enable user lingering so Rex starts at boot":
                task["ansible.builtin.command"]["creates"] = str(linger_marker)
            block.append(task)
        tasks[0]["block"] = block

        variables = {
            "ansible_facts": {
                "user_dir": str(self.home),
                "user_id": "devbox-test",
                "user_uid": uid,
            },
        }

        socket_state.write_text("inactive\n")
        socket_enabled.write_text("disabled\n")
        service_state.write_text("inactive\n")
        ts_status_file.write_text(json.dumps({"BackendState": "NeedsLogin"}))
        ts_serve_file.write_text("{}")

        self.play(tasks, variables, check=True)
        self.assertFalse(sources_file.exists())
        self.assertFalse(prefs_file.exists())
        self.assertFalse(
            (self.home / ".config/systemd/user/rex.service.d/10-devbox.conf").exists()
        )
        self.assertFalse(ts_serve_calls.exists())

        self.play(tasks, variables)
        self.assertIn("URIs: https://pkgs.superlogical.com/rex/apt", sources_file.read_text())
        self.assertIn("Suites: preview", sources_file.read_text())
        self.assertIn("Pin: origin pkgs.superlogical.com", prefs_file.read_text())
        self.assertIn("Pin-Priority: -1", prefs_file.read_text())
        service_drop_in = (
            self.home / ".config/systemd/user/rex.service.d/10-devbox.conf"
        ).read_text()
        self.assertIn(
            "ExecStart=/usr/bin/rex server run --log-format text --extra-listen tailnet-serve://%t/rex/serve.sock",
            service_drop_in,
        )
        self.assertIn("UnsetEnvironment=SSH_CLIENT SSH_CONNECTION SSH_TTY", service_drop_in)
        socket_drop_in = (
            self.home / ".config/systemd/user/rex.socket.d/10-devbox.conf"
        ).read_text()
        self.assertIn("ListenStream=%t/rex/serve.sock", socket_drop_in)
        self.assertTrue(linger_marker.exists())
        self.assertEqual(socket_enabled.read_text().strip(), "enabled")
        self.assertEqual(socket_state.read_text().strip(), "active")
        self.assertEqual(service_state.read_text().strip(), "active")
        self.assertFalse(ts_serve_calls.exists())

        systemctl_calls.unlink()
        ts_status_file.write_text(json.dumps({"BackendState": "Running"}))
        ts_serve_file.write_text(
            json.dumps({
                "TCP": {"443": {"HTTPS": True}},
                "Web": {
                    "en.example.ts.net:443": {
                        "Handlers": {"/": {"Proxy": "http://127.0.0.1:3773"}}
                    }
                },
            })
        )
        self.play(tasks, variables)
        self.assertEqual(
            ts_serve_calls.read_text().strip(),
            f"serve --bg --https=7297 unix:{expected_socket}",
        )
        self.assertNotIn("stop rex.socket", systemctl_calls.read_text())

        self.assert_no_changes(self.play(tasks, variables))


class ScreenshotTest(unittest.TestCase):
    def test_shortcut_starts_interactive_capture_in_the_configured_pictures_directory(self):
        with tempfile.TemporaryDirectory(prefix="screenshot-test-") as directory:
            home = Path(directory)
            bin_dir = home / ".local/libexec"
            bin_dir.mkdir(parents=True)
            xdg = bin_dir / "xdg-user-dir"
            xdg.write_text(
                '#!/bin/sh\ntest "$1" = PICTURES && printf "%s\\n" "$HOME/Custom Pictures"\n'
            )
            screenshot = bin_dir / "hyprscreenshot"
            screenshot.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            for path in (xdg, screenshot):
                path.chmod(0o755)

            config = (REPO / "dotfiles/hyprland/.config/hypr/hyprland.conf").read_text()
            binding = "bind = SUPER SHIFT, S, exec, "
            command = next(
                line.removeprefix(binding)
                for line in config.splitlines()
                if line.startswith(binding)
            )
            result = subprocess.run(
                ["/bin/sh", "-c", command],
                env={
                    **os.environ,
                    "HOME": str(home),
                    "PATH": f"{bin_dir}:{os.environ['PATH']}",
                },
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "--output-dir",
                    str(home / "Custom Pictures/Screenshots"),
                ],
            )


class VicinaeDmenuPickersTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="vicinae-pickers-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "TEST_ROOT": str(self.root),
        }

    def command(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/bin/sh\nset -eu\n{body}\n")
        path.chmod(0o755)

    def test_hyprland_uses_vicinae_for_launcher_and_clipboard_history(self):
        session = (REPO / "dotfiles/hyprland/.config/hypr/hyprland.conf").read_text()
        self.assertIn("$menu = vicinae toggle", session)
        self.assertIn("exec-once = vicinae server", session)
        self.assertIn(
            "bind = SUPER, V, exec, vicinae vicinae://launch/clipboard/history",
            session,
        )
        self.assertIn("match:namespace = vicinae", session)
        self.assertNotIn("fuzzel", session)
        self.assertNotIn("cliphist", session)
        self.assertFalse(
            (REPO / "dotfiles/hyprland/.config/hypr/clipboard-history").exists()
        )
        self.assertFalse((REPO / "dotfiles/hyprland/.config/fuzzel").exists())

    def test_audio_output_marks_active_sink_and_selects_by_vicinae_index(self):
        sinks = [
            {
                "id": 42,
                "type": "PipeWire:Interface:Node",
                "info": {
                    "props": {
                        "media.class": "Audio/Sink",
                        "node.description": "Built-in Audio",
                    }
                },
            },
            {
                "id": 57,
                "type": "PipeWire:Interface:Node",
                "info": {
                    "props": {
                        "media.class": "Audio/Sink",
                        "node.description": "USB Headphones",
                    }
                },
            },
        ]
        (self.root / "sinks.json").write_text(json.dumps(sinks))
        self.command("pw-dump", 'cat "$TEST_ROOT/sinks.json"')
        self.command(
            "wpctl",
            'case "$1" in\n'
            '  inspect) printf "id 42, type PipeWire:Interface:Node\\n" ;;\n'
            '  set-default) printf "%s\\n" "$2" > "$TEST_ROOT/default-sink" ;;\n'
            'esac',
        )
        self.command(
            "vicinae",
            'test "$1" = dmenu\n'
            'test "$2" = --format\n'
            'test "$3" = index\n'
            'cat > "$TEST_ROOT/menu-items"\n'
            'printf "1\\n"',
        )
        result = subprocess.run(
            [str(REPO / "dotfiles/hyprland/.config/waybar/audio-output")],
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / "menu-items").read_text().splitlines(),
            ["* Built-in Audio", "  USB Headphones"],
        )
        self.assertEqual((self.root / "default-sink").read_text().strip(), "57")

    def test_power_menu_cancel_exits_cleanly_without_running_actions(self):
        self.command("vicinae", 'test "$1" = dmenu\ncat > /dev/null\nexit 1')
        self.command("loginctl", 'echo called > "$TEST_ROOT/called"')
        result = subprocess.run(
            [str(REPO / "dotfiles/hyprland/.config/waybar/power-menu")],
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / "called").exists())

    def test_network_toggle_uses_vicinae_dmenu_for_disconnect_confirmation(self):
        self.command(
            "nmcli",
            'case "$1" in\n'
            '  -t) printf "wlan0:wifi\\n" ;;\n'
            '  -g) printf "100 (connected)\\n" ;;\n'
            '  device) printf "%s\\n" "$*" > "$TEST_ROOT/nmcli-call" ;;\n'
            'esac',
        )
        self.command(
            "vicinae",
            'test "$1" = dmenu\ncat > "$TEST_ROOT/net-menu"\nprintf "Disconnect wlan0\\n"',
        )
        result = subprocess.run(
            [str(REPO / "dotfiles/hyprland/.config/waybar/network-toggle"), "wifi"],
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.root / "nmcli-call").read_text().strip(), "device disconnect wlan0"
        )


if __name__ == "__main__":
    unittest.main()
