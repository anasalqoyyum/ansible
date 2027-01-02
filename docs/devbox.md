# Dedicated Ubuntu devbox

Target: Geekom A5, Ryzen 7 7730U, 32 GB RAM, 1 TB SSD, Ubuntu Desktop
26.04 LTS on x86_64. Run provisioning as your regular development user. Do not
run the bootstrap with `sudo`, or use this profile inside WSL.

## Before installing

Install Ubuntu manually with a monitor and keyboard attached. Create a regular
user with sudo access, connect Ethernet, install Ubuntu updates, and keep a local
password for sudo and physical recovery. Choose a hostname such as `devbox`.
Have the existing SSH private key on your connecting computer and the Ansible
Vault password available for the optional outbound-key restore.

Use these installer choices:

- Leave disk encryption off. The devbox must boot unattended after a power cut.
  Passphrase-based LUKS stops boot before networking and Tailscale start, so
  nobody can unlock it remotely. TPM-backed unlock is also out, because a
  firmware, Secure Boot, or kernel change can drop it back to a passphrase
  prompt. Anyone who takes the machine or its SSD can read the disk. If that
  happens, remove the device from Tailscale, revoke its GitHub and AI tool
  sessions, sign out the agent Chrome profile's websites, and rotate the
  outbound SSH key if you restored it.
- Leave **Install third-party software for graphics and Wi-Fi hardware**
  unchecked. The 7730U's Radeon graphics use Ubuntu's open-source `amdgpu`
  driver. If `ubuntu-drivers devices` lists a
  driver later, install it with `sudo ubuntu-drivers install`.
- Leave **Download and install support for additional media formats**
  unchecked. Nothing plays media on the devbox, and Chrome bundles its own
  codecs. Run `sudo apt install ubuntu-restricted-extras` later if you need them.
- Leave **Use Active Directory** unchecked and create a local user.

Ansible does not configure disk encryption or unlocking. Adding encryption later
means reinstalling Ubuntu and repeating the acceptance tests.

The devbox boots into Hyprland through GDM automatic login. SSH, Tailscale, and
the T3 Code server start independently of the desktop. Anyone at the keyboard
can act as you while the desktop is unlocked, including with root access if you
enable [passwordless sudo](#optional-passwordless-sudo).
The opt-in agent desktop is a separate virtual XFCE desktop that a systemd user
manager starts at boot through `loginctl enable-linger`. It also
belongs to your user: anyone who can access its forwarded VNC connection can act
as you. This is intended for a dedicated, single-user machine.

Chrome uses a dedicated directory, `~/.local/share/devbox/chrome`, and
`--password-store=basic` so a login-unlocked GNOME keyring is not required after
boot. The normal Chrome and Helium launchers also use `--password-store=basic`.
Chrome's basic store does not provide the protection of a locked desktop
keyring. Keep sensitive personal browsing in another profile, avoid saving
passwords there, and protect physical access. The directory is mode `0700`.
Logged-in websites still grant agents the permissions of those accounts.

Provisioning enables UFW with incoming traffic denied except SSH on port 22,
which is open on every interface, including the LAN and Tailscale. SSH accepts
keys only. Existing UFW rules are retained, so audit them on an existing system.
Do not forward SSH, VNC, BrowserSkill, or application ports on your router.

## What Ansible does

| Automatic | Manual or interactive |
| --- | --- |
| Reuse shared Git, Zsh, Herdr, Neovim, Stow, mise, language runtimes, Rust, Cargo, Docker/Compose, AI CLIs, and BrowserSkill CLI tasks | Install Ubuntu unencrypted, without third-party drivers or extra media formats |
| Sync managed dotfiles without replacing local auth, sessions, or caches | Authenticate Tailscale, GitHub, Codex, and other AI tools |
| Install CLIProxyAPI core and keep it running with a lingering systemd user service | Authenticate upstream providers and set the client API key |
| Start the standalone T3 Code Nightly server at boot | Pair T3 clients and authenticate any providers that need a login |
| Install the optional OpenBot agent server only with `--tags openbot` | Sign in to OpenBot, connect providers, and optionally authorize its T3 Code MCP connection |
| Install or update Chrome stable, the latest Helium AppImage, Ghostty's latest community Ubuntu package, Obsidian, OBS Studio, Spotify, and the T3 Code Nightly desktop app; install Zed | Sign in to the desktop apps as needed |
| Install OpenVPN and WireGuard clients with graphical connection controls | Import your VPN profiles and test connections to your VPN servers |
| Install Hyprland with Waybar, Vicinae, Hokum notifications, a wallpaper, and an idle lock screen, and start it at boot | Opt into text-console boot on a dedicated headless devbox |
| Create `~/repo/` and `~/repo/worktrees/` | Clone your development repositories when needed |
| Install, enable, and start native OpenSSH and Tailscale | Restore outbound SSH files using Ansible Vault if wanted |
| Authorize the existing `.ssh/id_ed25519.pub` without removing other authorized keys | Install and connect the BrowserSkill Chrome extension |
| Configure Chrome's agent profile, a virtual display, and XFCE only with `--tags devbox-desktop` | Configure BIOS power recovery and test the actual machine |
| Mask suspend/hibernate targets and set `vm.swappiness` to 10 without changing CPU idle states | Revoke the devbox's credentials if the machine is lost or stolen |

The BrowserSkill skill comes from
`dotfiles/agents/.agents/skills/browser-skill/`. Codex reads the shared agent skills;
Claude links to the same managed copy. Ansible does not run `bsk install-skill`.
The existing Codex `approval_policy = "never"` and
`sandbox_mode = "danger-full-access"` remain unchanged.

## Initial bootstrap

At the Ubuntu console:

```bash
sudo apt update
sudo apt install -y git
mkdir -p ~/repo
git clone https://github.com/anasalqoyyum/ansible.git ~/repo/ansible
cd ~/repo/ansible
bash run-devbox.sh
# Equivalent: make setup-devbox
```

Enter your sudo password when prompted. Bootstrap installs Ansible if needed,
installs the declared collections, and runs `local-devbox.yml`. Ubuntu Desktop
keeps FUSE 3; the profile installs `libfuse2t64` for the shared AppImages instead of the conflicting `fuse` package. The broad shared
mise configuration installs more than the languages listed here. Downloads and
Rust builds can take time. You can rerun a failed bootstrap after fixing its
cause.

The default authorized public key is `.ssh/id_ed25519.pub` in this repository.
To add a different connecting computer's public key instead:

```bash
bash run-devbox.sh -e devbox_authorized_key_file=/absolute/path/client-key.pub
```

Never supply a private key as this input. Provisioning appends the public key to
`~/.ssh/authorized_keys`, enables public-key authentication, disables password
and keyboard-interactive SSH login, and prohibits root SSH login. It switches
Ubuntu's SSH socket activation to the enabled `ssh.service` and verifies that
port 22 answers locally. Verify a real key-authenticated connection before
removing the monitor; the port check alone cannot prove authentication works.

SSH validation checks both the global settings and settings for your development
user. It uses `100.64.0.1` as a representative Tailscale client address and host.
If an existing SSH configuration uses `Match Address` or `Match Host`, supply
your connecting computer's actual Tailscale IP and host name so those rules are
evaluated:

```bash
bash run-devbox.sh \
  -e 'devbox_ssh_client_address=<client-tailscale-ip>' \
  -e 'devbox_ssh_client_host=<client-host-name>'
```

Repeat validation for each allowed client when their matching rules differ.

Private SSH keys and SSH client config are not restored by the bootstrap.
Restore the existing Vault-managed files explicitly, without rotation:

```bash
cd ~/repo/ansible
make ssh-devbox-vault
```

This prompts for the Vault password. Sensitive copies use `no_log` and disable
Ansible diffs. The encrypted private key remains passphrase-protected after Vault
decryption. Use `ssh-agent` and `ssh-add ~/.ssh/id_ed25519` when needed; its
passphrase is an interactive step, not stored in Git or a service. Do not print
private keys or run the setup with shell tracing. Vault encryption is preserved
in the repository; the intentional private-key destination is mode `0600`.

Log out and reconnect after provisioning for Docker group membership and shell
changes. Membership in the Docker group gives effective root privileges. The
physical GNOME desktop and the virtual XFCE desktop are separate sessions.

## Optional passwordless sudo

Normal setup does not enable passwordless sudo. To allow unattended installs and
updates, explicitly run this devbox-only task once:

```bash
cd ~/repo/ansible
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags devbox-passwordless-sudo --ask-become-pass
```

This asks for your password once and installs
`/etc/sudoers.d/99-devbox-nopasswd`, reserved for this task, with root ownership
and mode `0440`. Ansible validates the rule with `visudo` before installing it.
The rule grants the development user passwordless access to **all root commands**,
not just T3 Code updates. Every app, script, or coding agent running as that user
can then become root without authentication. Restricting remote access through
Tailscale does not protect against a compromised local app or account. This also
removes the sudo password barrier for anyone using the automatically logged-in
physical desktop. Keep your account password for recovery.

Keep the current SSH session open while checking the complete sudoers policy and
testing without cached authentication:

```bash
sudo visudo -c
"${ANSIBLE_BECOME_EXE:-sudo}" -k -n true
"${ANSIBLE_BECOME_EXE:-sudo}" -l
```

The second command should succeed silently. Inspect the last command's policy
listing for `NOPASSWD: ALL`; other sudoers rules can override this task's rule.
These checks must run as your development user, not from a root shell.

For subsequent updates, omit `--ask-become-pass`. For example:

```bash
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags t3code
```

The helper selects classic sudo where sudo-rs breaks Ansible's password prompt.
It may install classic sudo if it is missing. `run-devbox.sh` and Make targets
that include `--ask-become-pass` still ask for a password even when the sudo rule
allows passwordless access. Use `ansible-playbook` directly to avoid that prompt.
Normal setup and broad tags such as `devbox` and `install` do not select this task
or remove a previously enabled rule.

To remove only this task's rule and return to your other sudo policies:

```bash
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags devbox-passwordless-sudo \
  -e '{"devbox_passwordless_sudo_enabled": false}' --ask-become-pass
sudo visudo -c
```

## CLIProxyAPI core

The devbox profile installs the latest Linux amd64 release of
[CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI/releases), verifies
its SHA-256 digest, and enables `cli-proxy-api.service` as a systemd user service.
User lingering starts it at boot before login and keeps it running after logout.
Systemd restarts the process if it exits. Install or update only the core with:

```bash
ansible-playbook local-devbox.yml --tags cliproxyapi --ask-become-pass
```

Rerunning also restarts the service if its running executable differs from the
installed binary, recovering a missed restart even when no files change.
An up-to-date running service is left alone.

The API listens at `http://127.0.0.1:8317/v1`. Its configuration is
`~/.config/cliproxyapi/config.yaml`, with a generated client key under
`access.api-keys`. Set `CPA_PROXY_API_KEY` to that key when using the managed
Codex provider. The control panel is enabled at
`http://127.0.0.1:8317/management.html` on new installations. The initial management
password is saved in `~/.config/cliproxyapi/management-key` with user-only
permissions. CLIProxyAPI hashes the password in `config.yaml` on startup, so use the saved password to
sign in. Management access is restricted to localhost.
Provisioning preserves existing configuration and OAuth credentials in
`~/.cli-proxy-api`. Authenticate a provider before making model requests, for
example:

```bash
cli-proxy-api -config "$HOME/.config/cliproxyapi/config.yaml" -codex-login
systemctl --user status cli-proxy-api.service
journalctl --user -u cli-proxy-api.service -f
```

After editing the configuration, use
`systemctl --user restart cli-proxy-api.service` to apply it.
This service is devbox-only. The macOS profile already installs the
`cliproxyapi` Homebrew formula, but does not start it with `brew services`.

### T3 Code usage limits

T3 Code can show subscription limits for the proxy's accounts. In T3 Code, open
**Settings → Usage providers**, add a CLIProxyAPI source with the URL
`http://127.0.0.1:8317`, and enter the management password from
`~/.config/cliproxyapi/management-key`.

T3 Code's own Antigravity provider cannot show limits while Antigravity keeps
its Google sign-in in the system keyring, because T3 Code reads them from
`antigravity-acp/acp_token.json` in the provider profile. As a workaround, sign
in to Antigravity on the proxy as well:

```bash
cli-proxy-api -config "$HOME/.config/cliproxyapi/config.yaml" -antigravity-login
```

New configurations exclude every Antigravity model under
`oauth.excluded-models`, so the proxy reads the account's quota but never routes
requests to it. Using Antigravity sign-ins from third-party clients can get an
account restricted. Provisioning does not change an existing `config.yaml`, so
add the block by hand on older installations:

```yaml
oauth:
  excluded-models:
    antigravity:
      - "*"
```

Do not disable the Antigravity account instead: T3 Code skips disabled
accounts. To confirm the exclusion, check that `/v1/models` lists no Gemini or
Claude models.

## Optional OpenBot agent server

[OpenBot](https://openbot.run/) runs generic agents, browser automation and
scheduled workflows independently of T3 Code. Install it after the normal devbox
bootstrap:

```bash
ansible-playbook local-devbox.yml --tags openbot --ask-become-pass
```

Ansible downloads a revision of the
[official server installer](https://github.com/openbot-hub/openbot/blob/main/docs/self-hosted-server.md)
with a pinned SHA-256 digest into a root-owned cache. The installer verifies the
latest release's AppImage against its SHA-512 manifest. It installs
`openbot.service` and its update units, creates a dedicated `openbot` system user,
and sets up its own virtual displays and keyring. OpenBot does not need the
physical desktop or the optional `devbox-desktop` services. Ansible caps the
service's memory at 8 GiB so coding agents and builds have memory available.
Use `sudo systemctl edit openbot.service` to override this limit if needed.

The native installer changes the host's AppArmor profile for bubblewrap on
Ubuntu 26.04. This affects all users, not only OpenBot. Review the upstream
installer and its [AppArmor change](https://github.com/openbot-hub/openbot/blob/main/docs/self-hosted-server.md#how-it-works)
before running the tag. The service account is a Unix permission boundary, not
a container. Do not grant it sudo or Docker access, and keep your development
home, SSH credentials, repositories and browser profile inaccessible to it.
Even with a separate account, agents can reach local network services. OpenBot
uses its own application data and provider sign-ins.

### Sign in and connect your phone

```bash
sudo openbot status
sudo openbot login --name Devbox
sudo openbot mobile-connect
```

Sign in using the OpenBot email code. In the phone app, sign in with the same
account or scan the Mobile Connect QR code. The phone uses OpenBot's account and
signaling services; no additional inbound ports or Tailscale proxy are required.
This is self-hosted execution, not a self-hosted OpenBot account service.
Do not save the sign-in code or QR code in Git.

### Use the existing CLIProxyAPI service

OpenBot can authenticate its own providers, or reuse the local CLIProxyAPI
service on this devbox (`http://127.0.0.1:8317/v1`).

The isolated `openbot` service user cannot access the development user's
`~/.local/bin/codex`. Before connecting Codex, either download it in OpenBot
under **Server settings → Providers → ChatGPT** (OpenBot manages and updates
its copy under `/var/lib/openbot/.config/OpenBot/provider-runtimes/`), or copy
a standalone Codex release directory (binaries and runtime files only, no
credentials) into `/var/lib/openbot/.local/lib/codex`, symlink
`/var/lib/openbot/.local/bin/codex`, and `chown -R openbot:openbot` it.

There are two ways to point OpenBot's Codex provider at CLIProxyAPI:

1. **Full model list via `/var/lib/openbot/.codex/config.toml` (recommended
   when using extra CLIProxyAPI models such as `kenari/*`).** Use
   `dotfiles/codex/.codex/config.toml` as reference for the
   `[model_providers.cliproxyapi]` block, enable `model_provider = "cliproxyapi"`,
   keep `api_key_model_discovery = true`, and add
   `model_catalog_url = "http://127.0.0.1:8317/v1/models"` so Codex queries
   CLIProxyAPI's `/v1/models` endpoint instead of falling back to its built-in
   15-model OpenAI catalog:

   ```toml
   model_provider = "cliproxyapi"

   [features]
   api_key_model_discovery = true

   [model_providers.cliproxyapi]
   name = "EasyCLIProxyAPI"
   base_url = "http://127.0.0.1:8317/v1"
   model_catalog_url = "http://127.0.0.1:8317/v1/models"
   wire_api = "responses"
   supports_websockets = true
   capabilities.remote_compaction = "v2"
   ```

   Preserve any existing OpenBot sections in `/var/lib/openbot/.codex/config.toml`
   (such as `[mcp_servers.computer_use]`), and leave `OPENAI_BASE_URL` unset in
   OpenBot's **Providers → ChatGPT → Environment** page so OpenBot does not
   override `model_provider` with `openbot_environment`. After editing, remove
   `/var/lib/openbot/.codex/models_cache.json` and run `sudo openbot restart` to
   refresh the model list.

   If CLIProxyAPI has no `access.api-keys` configured (loopback/tailnet-only
   setup), omit `env_key` and `OPENAI_API_KEY`; Codex reports
   `requiresOpenaiAuth: false` and OpenBot marks Codex available without a
   ChatGPT sign-in. If CLIProxyAPI requires a client key, add
   `env_key = "OPENAI_API_KEY"` and set `OPENAI_API_KEY` as a secret in
   OpenBot's **Providers → ChatGPT → Environment** page.

2. **Quick redirect via OpenBot provider environment variables (built-in OpenAI
   model list only).** In OpenBot's **Server settings → Providers → ChatGPT**,
   open **Environment** and set:

   | Variable | Value |
   | --- | --- |
   | `OPENAI_BASE_URL` | `http://127.0.0.1:8317/v1` |
   | `OPENAI_API_KEY` | A CLIProxyAPI client key from `access.api-keys` (omit if CLIProxyAPI has no client keys) |

   This routes Codex `POST /v1/responses` calls to CLIProxyAPI, but Codex keeps
   its built-in 15-model OpenAI catalog and does not list extra proxy models.

Store any client key as a secret in OpenBot. Do not use the management password
or copy the development user's provider authentication files. A separate client
key lets you revoke OpenBot's access without changing T3 Code's key. Both
applications consume the upstream account quotas. See OpenBot's
[provider variables](https://github.com/openbot-hub/openbot/blob/main/docs/architecture/providers.md#provider-variables).

### Delegate coding tasks to T3 Code

Keep T3 Code as the owner of coding threads and worktrees. OpenBot can call its
[outside-agent MCP tools](https://github.com/pingdotgg/t3code/blob/main/docs/user/outside-agents.md)
without copying T3's database or running commands as the development user.

1. Verify that the existing tailnet-only T3 HTTPS proxy is running with
   `tailscale serve status`. Open T3's Settings → Sharing & access and copy its
   MCP URL, or run `t3 mcp url` on the devbox. Use the tailnet HTTPS address
   ending in `/mcp`; don't publish a new port.
2. In OpenBot, select the devbox server and add a custom MCP server named
   `t3-code` with that HTTPS URL. Sign in and approve the OAuth request in T3.
   Start with read-only access; grant Supervised access if the agent should also
   launch or message coding threads.
3. Test listing T3 projects and threads. Grant the MCP server only to the
   OpenBot agents that need it, then launch a small supervised coding task with
   `t3_thread_launch` and use `t3_thread_read` or `t3_thread_wait` to follow it.
   Confirm the thread appears in the ordinary T3 Code client.

This connection is optional and requires interactive authorization. Do not
grant Full access by default: T3 can run commands as the development user.
Revoke the connection from T3's Sharing & access settings when it is no longer
needed. Direct access to the development user's files is not needed.

### Updates and recovery

Reapplying the tag preserves existing OpenBot data and does not reinstall an
already installed server. Use upstream's upgrade command after finishing
active OpenBot work:

```bash
sudo openbot update
sudo openbot status
sudo openbot logs
systemctl is-enabled openbot.service
systemctl is-active openbot.service
systemctl show openbot.service -p User -p MemoryMax
```

OpenBot also manages its update timer. Keep its service user's home and keyring
data under `/var/lib/openbot`, `/srv/openbot-hosted` and `/srv/openbot-keyring`
together in a consistent backup taken while OpenBot is stopped. Protect the
backup as you would the provider credentials. OpenBot updates can migrate its
database; do not roll back a binary against a migrated database.

Before using it unattended, reboot and confirm OpenBot is online from the
phone, T3 Code still opens existing threads, and the memory limit is applied.
Test a provider request and the optional supervised MCP handoff. Ansible's
regression tests do not establish real account sign-in or OAuth compatibility.

## Desktop applications

Normal provisioning installs Chrome, Helium, Ghostty, Zed, Obsidian, OBS Studio,
Spotify, and T3 Code for the physical Ubuntu desktop. They do not require the opt-in
virtual desktop. To install or update just these applications:

```bash
ansible-playbook local-devbox.yml --tags devbox-apps --ask-become-pass
```

Use `--tags chrome`, `--tags helium`, `--tags ghostty`, `--tags zed`,
`--tags obsidian`, `--tags obs-studio`, `--tags spotify`, or `--tags t3code` to update only one.
Each run resolves the current release rather than keeping a pinned version,
except Zed, which updates itself.

Chrome uses Google's current stable amd64 `.deb`. The `devbox-desktop` tag also
installs Chrome so the opt-in agent desktop still works on its own.

Helium uses the latest x86_64 AppImage from
[imputnet/helium-linux](https://github.com/imputnet/helium-linux/releases), linked
by [Helium's download page](https://helium.computer/download). Ansible verifies
the GitHub release asset's SHA-256 digest and installs it at
`/opt/helium/helium.AppImage`, with a `helium` command and an application-menu
launcher. The `helium` tag installs `libfuse2t64` without replacing Ubuntu's FUSE 3.
On its first launch, Helium may ask for administrator authorization to install
its AppArmor profile, as implemented by its upstream AppImage wrapper. The
launcher does not disable the Chromium sandbox or change your default browser.

Ghostty uses the latest stable `.deb` from
[ghostty-ubuntu](https://github.com/mkasberg/ghostty-ubuntu/releases), the community
build linked by [Ghostty's install docs](https://ghostty.org/docs/install/binary#debian-and-ubuntu).
This may be newer than Ubuntu's official package. It is a third-party build, not
an official Ghostty binary. Ansible selects the Ubuntu 26.04 amd64 asset directly
instead of executing the community install script. The Ghostty tasks also install
`wl-clipboard`, which provides `wl-copy` and `wl-paste` for CLI clipboard access
on Wayland. Install just this dependency with `--tags clipboard`.

Zed uses the official installer, `curl -fsSL https://zed.dev/install.sh | sh`,
which unpacks the stable release into `~/.local/zed.app` and links
`~/.local/bin/zed`. It runs only when `~/.local/bin/zed` is missing, because Zed
updates itself. Its settings come from the shared `dotfiles/zed` package.

Obsidian uses the latest stable amd64 `.deb` from the official
[Obsidian releases](https://github.com/obsidianmd/obsidian-releases/releases).
Provisioning verifies its SHA-256 release digest before installing it.

OBS Studio uses the official `ppa:obsproject/obs-studio` Ubuntu repository and
updates to the newest package available for Ubuntu 26.04. On Hyprland, add a
Screen Capture source using PipeWire and choose the screen or window through
the desktop portal. The profile already installs Hyprland's desktop portal
backend.
Install or update just these two apps with:

```bash
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags obsidian,obs-studio --ask-become-pass
```

Spotify uses its official stable Debian repository to install or update
`spotify-client` for amd64. The repository uses Spotify's signing key through
`Signed-By`. Install or update it with:

```bash
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags spotify --ask-become-pass
```

T3 Code uses the newest published nightly from
[pingdotgg/t3code](https://github.com/pingdotgg/t3code/releases), sorted by
publication time among the latest 100 releases. It verifies the x86_64 AppImage's
SHA-256 release digest and installs it as your user at
`~/.local/share/t3code/t3code.AppImage`, with a `~/.local/bin/t3code` command and
application-menu entry. The file and its directory remain user-owned, so T3 Code's
in-app updater can replace it without sudo or a Polkit password prompt. A narrowly
attached AppArmor profile permits Electron's user namespace sandbox on Ubuntu;
the launcher does not disable sandboxing. AppImage packaging itself is not a sandbox.

The task removes the old `t3code` Debian package without purging your application
data. Existing settings and sessions in `~/.config/t3code-v2` are retained. Close
T3 Code before migrating an existing Debian installation, then reopen it using the
new command or application-menu entry.

Provisioning selects nightlies, never stable releases, and fails if no nightly is
found or the newest nightly lacks a matching AppImage or checksum. It does not
silently install an older build. Rerunning the task installs the newest nightly
from that release query. The AppImage also has an in-app updater.

### T3 Code server at boot

The standalone nightly `t3` command runs the official `t3code.service` as the
development user. Systemd starts its user manager before login because lingering
is enabled. The server uses `~/.t3/userdata` for its database, settings, and client
sessions. The service PATH includes binaries in `~/.local/bin` and mise shims.

For an existing desktop install, finish active T3 work, take a consistent backup
of `~/.t3/userdata` after quitting T3, then run the following as your development
user. The background service opens the same data directory. The **T3 Code
(Nightly)** launcher in Vicinae opens the desktop client with its embedded server
disabled.

```bash
ansible-playbook local-devbox.yml --tags devbox-recovery --ask-become-pass
systemctl get-default
loginctl show-user "$USER" -p Linger
systemctl --user is-enabled t3code.service
systemctl --user is-active t3code.service
curl --fail --silent --show-error http://127.0.0.1:3773/.well-known/t3/environment
```

Use `--tags t3code-server` to update only the server, or `--tags t3code` for
only the AppImage. To fix **This T3 home is unavailable** on a provisioned
devbox, quit the desktop app and apply `--tags t3code-client`. This updates
the desktop setting without restarting the background server.

Pair the desktop client once. In **Settings → Environments → Add environment**,
choose **Remote link**. Enter `http://127.0.0.1:3773` as the host and the
one-time token printed by the following command as the pairing code. The
desktop saves the connection for later launches.

```bash
~/.local/bin/t3 auth pairing create --ttl 5m
```

The server task seeds `~/.t3/service.env` on first install and preserves an
existing file. Keep the loopback listener on port 3773 for the desktop client
and the Tailscale proxy.

On a new devbox, authenticate Tailscale and enable HTTPS for the tailnet first.
If port 443 is available, run the following command on the devbox. It creates
a persistent, tailnet-only proxy.

```bash
sudo tailscale serve --bg --https=443 http://127.0.0.1:3773
tailscale serve status
```

An existing proxy to that address also works with the standalone service. Open
the HTTPS URL shown by `tailscale serve status` from another tailnet device.
If the client needs to pair again, run `~/.local/bin/t3 pair --tailscale` on the
devbox and use the short-lived pairing link privately. Provider CLIs that use
GNOME Keyring for their own sign-in can use the
[optional passwordless Login keyring](#optional-passwordless-login-keyring).
See the [upstream background service guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/background-service.md).

### T3 Code browser on Ubuntu

The devbox playbook runs T3's browser setup after installing or updating
the standalone server CLI. On a machine that already has the CLI, you can
repair the browser without updating or restarting the server.

```bash
ansible-playbook local-devbox.yml --tags t3code-browser --ask-become-pass
```

To run the same setup manually, use the development user's shell so
`$HOME` expands before sudo runs.

```bash
sudo "$HOME/.local/bin/t3" browser setup --base-dir "$HOME/.t3"
```

The desktop AppImage profile covers Electron. The server launches a separate
headless Chrome. T3 installs missing browser libraries and fonts and loads
`/etc/apparmor.d/t3-chrome-headless-shell` to allow Chrome to create user
namespaces. AppArmor reloads the profile at boot. Its path pattern matches
any `**/tools/chrome-headless-shell/*/*/chrome-headless-shell` installation
on the host, including new Chrome versions and other users' installations.

Retry the page in T3's browser. If it still fails, check that the profile
is loaded and that AppArmor starts at boot.

```bash
sudo grep -F t3-chrome-headless-shell /sys/kernel/security/apparmor/profiles
systemctl is-enabled apparmor
```

### Optional T3 Code access from the LAN

For direct access on a trusted LAN, pass `-e devbox_t3code_initial_lan=true`
when first provisioning the server. On an existing service, edit
`~/.t3/service.env` to set `T3CODE_LAN=true`, remove any loopback
`T3CODE_HOST` override, then run `~/.local/bin/t3 service restart`.

With T3 Code running, check its listening address and your LAN settings:

```bash
ss -ltn 'sport = :3773'
ip -br -4 address
ip -4 route show scope link
```

The listener must include the devbox's LAN address. `0.0.0.0:3773` works for
IPv4; `127.0.0.1:3773` does not. A firewall rule cannot make a loopback-only
listener reachable from another machine.

The example below uses Wi-Fi interface `wlp3s0`, devbox IP `192.168.1.159`,
and LAN subnet `192.168.1.0/24`. Replace them with your own values. If T3 Code
uses a different port, substitute it in the commands and URL.

```bash
sudo ufw allow in on wlp3s0 from 192.168.1.0/24 to 192.168.1.159 port 3773 proto tcp
sudo ufw status verbose
```

Open `http://192.168.1.159:3773` from another machine on the LAN to verify
access. Do not forward this port on your router. To remove the rule, rerun the
same command with `ufw delete allow` instead of `ufw allow`.

### Rex server at boot

The devbox playbook installs the `rex` package from Superlogical's official APT
repository (`preview` channel by default; override with `-e rex_channel=stable`)
and pins it in `/etc/apt/preferences.d/rex` above Ubuntu's unrelated Perl `rex`
package.

Systemd manages the personal server through the user units `rex.socket` and
`rex.service` with drop-ins in
`~/.config/systemd/user/rex.service.d/10-devbox.conf` and
`~/.config/systemd/user/rex.socket.d/10-devbox.conf`. User lingering keeps the
socket active at boot and after logout, and the service inherits
`~/.local/bin` and `~/.local/share/mise/shims` on `PATH`.

When host Tailscale is already connected, provisioning configures a persistent
Tailscale Serve proxy on HTTPS port `7297` forwarding to
`unix:/run/user/<uid>/rex/serve.sock` (owner-only via host `tailscaled`, keeping
port `443` free for T3 Code). On a brand-new devbox, authenticate Tailscale with
`sudo tailscale up` and then re-run:

```bash
ansible-playbook local-devbox.yml --tags rex-server --ask-become-pass
```

Verify the server and connect from a remote Rex client:

```bash
systemctl --user status rex.socket rex.service
rex server status
tailscale serve status
```

Add `https://<host>.<tailnet>.ts.net:7297` as a remote host in Rex on Windows or
macOS (SSH via `ssh://<user>@<host>` also connects to the same server). See
[docs/rex.md](rex.md).

### T3 agent memory and swap

Apply this after [initial bootstrap](#initial-bootstrap). On the 16 GiB devbox,
Claude's scratch files were taking up RAM and swap on `/tmp`, and parallel
Vitest workers triggered two system-wide OOM kills. Move Claude scratch to the
SSD, default Vitest to one worker per run, and aim for 8 GiB of total swap.

#### Put Claude scratch on the SSD

Use the same shell for the setup commands and run them as the devbox user.
Check that `/var/lib` is on the SSD and adjust the path if your disk layout
differs. Claude appends `claude-<uid>` to
`CLAUDE_CODE_TMPDIR`. [Claude Code environment variables](https://code.claude.com/docs/en/env-vars)

```bash
user_id=$(id -u)
scratch_root=/var/lib/t3-agent-scratch
scratch_dir="$scratch_root/claude-$user_id"
legacy_dir="/tmp/claude-$user_id"
findmnt -T /var/lib -o TARGET,SOURCE,FSTYPE
sudo install -d -m 0711 -o root -g root "$scratch_root"
sudo install -d -m 0700 -o "$user_id" -g "$(id -g)" "$scratch_dir"
```

On a machine that already has Claude files in `$legacy_dir`, quit T3 and stop
standalone Claude sessions before copying. Compare the copy with a checksum
dry run. Once the copy matches, rename the original directory out of the way.
Keep it until the bind mount and a new T3 session pass verification, then
remove the old copy.

```bash
rsync -aHAXxS -- "$legacy_dir/" "$scratch_dir/"
rsync -aHAXxS --dry-run --checksum --delete --itemize-changes -- "$legacy_dir/" "$scratch_dir/"
```

Add the line printed below once to `/etc/fstab` with `sudoedit`. The bind mount
lets resumed sessions and anything using the default `/tmp` path reach the same
files. [systemd mount units](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)

```bash
if [ ! -e "$legacy_dir" ] && [ ! -L "$legacy_dir" ]; then
  sudo install -d -m 0700 -o root -g root "$legacy_dir"
fi
printf '%s\t%s\tnone\tbind,nosuid,nodev,nofail,x-systemd.before=local-fs.target\t0\t0\n' \
  "$scratch_dir" "$legacy_dir"
```

#### Set the swap target

Check `swapon --show --bytes` and the existing `/etc/fstab` entries. Keep the
existing swap active and add only the shortfall. The example adds 4 GiB to a
machine with 4 GiB already configured. Use `8G` if there is no existing swap.
Skip file creation if the target is already met. These commands assume an ext4
root filesystem and enough free space.

```bash
extra_swap=/swap-extra.img
extra_swap_size=4G
sudo test ! -e "$extra_swap" && sudo test ! -L "$extra_swap" &&
  sudo install -m 0600 /dev/null "$extra_swap" &&
  sudo fallocate -l "$extra_swap_size" "$extra_swap" &&
  sudo mkswap "$extra_swap"
```

If you created the file, add `/swap-extra.img none swap sw,nofail 0 0` once to
`/etc/fstab`. Validate the file, reload systemd, and start the scratch mount.

```bash
sudo findmnt --verify &&
  sudo systemctl daemon-reload &&
  sudo systemctl start "$(systemd-escape --path --suffix=mount "$legacy_dir")"
```

Start the extra swap if you added it.

```bash
sudo systemctl start "$(systemd-escape --path --suffix=swap /swap-extra.img)"
```

#### Set and verify the service environment

Add these values to `~/.t3/service.env`. The Vitest default applies per
invocation to versions that support `VITEST_MAX_WORKERS`.
[Vitest worker settings](https://v4.vitest.dev/guide/migration.html#pool-rework)

```sh
CLAUDE_CODE_TMPDIR=/var/lib/t3-agent-scratch
VITEST_MAX_WORKERS=1
```

Finish active T3 work and run `~/.local/bin/t3 service restart`.
Run the following from a new T3 agent command. Expect the scratch path, worker
count `1`, an ext4 mount, matching directories, and about 8 GiB of total swap.
Use the agent shell or inspect the T3 backend process environment. The desktop
window process can omit these variables even when the agents inherit them.

```bash
printenv CLAUDE_CODE_TMPDIR VITEST_MAX_WORKERS
legacy_dir="/tmp/claude-$(id -u)"
findmnt -T "$legacy_dir" -o TARGET,SOURCE,FSTYPE
test "$legacy_dir" -ef "$CLAUDE_CODE_TMPDIR/claude-$(id -u)" && echo 'Same directory'
swapon --show
free -h
```

Repeat the checks after reboot. If the machine still stalls during parallel
work, check `vmstat 1` for sustained swap reads and writes (`si` and `so`), and
check the kernel journal for OOM kills with `sudo journalctl -k -b -g 'oom-kill:|Out of memory'`.

### OpenVPN and WireGuard

The devbox profile installs OpenVPN, its NetworkManager GUI plugin, WireGuard
tools, and GNOME Network settings for graphical connection controls. WireGuard
support is built into NetworkManager. Install only these clients with:

```bash
. ./utils/use-classic-sudo.sh
ansible-playbook local-devbox.yml --tags vpn --ask-become-pass
```

Open **VPN Connections** from the application menu, or right-click a Waybar
network icon, to open Network settings. Click **Add VPN**, choose the file import
option, and select your OpenVPN `.ovpn` or WireGuard `.conf` file. You can also
select **WireGuard** to enter a configuration manually. Use the switch next to
each profile to connect or disconnect. The NetworkManager applet runs in the
background to handle authentication prompts, with its tray icon hidden.

Profiles stay on the machine and are not managed by this repository. Importing a
profile does not verify a connection; connect with your own server configuration
to test authentication, routing, and DNS.

### Keyring and SSH-only use

The T3 Code server, SSH, Tailscale, and Docker start independently of GNOME
Keyring. GDM automatic login leaves a password-protected Login keyring locked.
Apps that read it can prompt you to unlock it.

#### Optional passwordless Login keyring

Use this manual step if an MCP client or agent stores credentials in the GNOME
Login keyring and needs to read them after a headless boot. An empty password
leaves every secret in that keyring unencrypted on disk, including existing
credentials. Anyone who can read the keyring files can recover those secrets.

1. If you booted to a text console, start the physical desktop with
   `sudo systemctl start display-manager.service`.
2. Open **Passwords and Keys** (`seahorse`) as the development user. If the app
   is missing, install it with `sudo apt install seahorse`.
3. Under **Passwords**, right-click **Login** and choose **Change Password**.
4. Enter the current keyring password. Leave both new password fields blank and
   confirm that you want to store the credentials unencrypted.
5. After the next reboot, connect over SSH before starting the desktop and run
   an MCP operation that uses an existing credential. It should succeed without
   an unlock prompt.

#### Browser and CLI credentials

Provisioning installs `google-chrome` and `helium` command wrappers with
`--password-store=basic`. Their application-menu launchers use those wrappers,
including Chrome's New Window and Incognito actions. The Chrome launcher
overrides the packaged desktop entry under `/usr/local/share/applications`.
Launching `/usr/bin/google-chrome-stable` or `/opt/helium/helium.AppImage`
directly bypasses the wrappers. GNOME Keyring and its existing secrets remain
unchanged.

Before applying this to existing browser profiles, close both browsers and back
up `~/.config/google-chrome` and `~/.config/net.imput.helium` if they exist.
Passwords and cookies encrypted with the previous keyring backend may be
unavailable with `basic`, so expect to sign in again. Restore the old launch
settings and profile backup if you need to return to the keyring backend.
The basic backend does not provide keyring encryption for browser secrets.

After reviewing that tradeoff, apply only the launcher changes:

```bash
ansible-playbook local-devbox.yml --tags keyring --ask-become-pass
```

This does not open browsers, change the login password, or unlock the keyring.
Launch each browser again and verify its command line on `chrome://version`.

Lazygit uses Git's authentication. For SSH remotes, load the outbound key with
`ssh-add ~/.ssh/id_ed25519` after connecting, or forward your client's SSH agent
with `ssh -A <user>@<devbox>`. `ssh-add -l` should then list an available key.
The local agent loses its loaded keys after reboot. Unattended Git operations
still require an available agent; these browser settings do not unlock SSH keys.

GitHub CLI credentials are separate. If `gh` also prompts for the desktop
keyring, authenticate once with file storage:

```bash
gh auth login --hostname github.com --git-protocol ssh --skip-ssh-key --insecure-storage
chmod 600 ~/.config/gh/hosts.yml
```

This stores the token in plain text in your user-only GitHub CLI configuration.
Provisioning does not migrate or print existing tokens. For unattended jobs,
`GH_TOKEN` supplied by the job's secret configuration also avoids the keyring.

### Hyprland

The `hyprland` tag builds Hyprland 0.54.3, which supports the Wayland capture
protocols HyprScreenshot needs. A local `hyprland.desktop` entry under
`/usr/local/share/wayland-sessions` points the existing **Hyprland** GDM session
at the newer launcher without modifying Ubuntu's package files. Accounts
without the source build still use Ubuntu's Hyprland. Keybindings follow
komorebi and yabai; see [window management](../misc/window-management.md).

Ubuntu 26.04 packages the GUI dialog helpers as `hyprland-qtutils`. Provisioning
installs it to provide `hyprland-dialog` and resolve the missing
`hyprland-guiutils` warning.

The authentication agent is built from `hyprpolkitagent` v0.2.0 with the
Hyprtoolkit revision pinned by that release. Ubuntu still packages v0.1.3.
The build installs under `~/.local/share/hyprpolkitagent/0.2.0`, with its own
toolkit library, and Hyprland starts `~/.local/libexec/hyprpolkitagent`.
The system Hyprland libraries remain managed by Ubuntu. Repeat provisioning
skips completed builds. Install it separately with `--tags hyprpolkitagent`.
The toolkit build locks a popup's weak parent pointer before casting it to
avoid a compilation bug in Ubuntu's Hyprutils 0.11.0 headers.

The managed `~/.config/hypr/hyprtoolkit.conf` sets the authentication dialog's
dark colors, blue accents, rounded controls, and Noto Sans font. Palette edits
apply to the next dialog without restarting the agent.

Press `super + shift + s`, drag to select an area, then press Enter or choose
**Copy and save**. HyprScreenshot saves a uniquely named, timestamped PNG to
`~/Pictures/Screenshots` (or `Screenshots` under your configured XDG Pictures
directory) and copies it to the clipboard using `wl-copy`. Press Escape to
cancel.

To provision the upgrade and its keybinding together, run this from an SSH
session or terminal:

```bash
ansible-playbook local-devbox.yml --tags hyprland,dotfiles --ask-become-pass
```

The first run builds Hyprland and HyprScreenshot from pinned sources. The
screenshot tool uses its own toolkit and libraries, leaving Ubuntu's libraries
in place. Once the build and config checks pass, provisioning enables GDM
automatic login and saves **Hyprland** as the login session. If an earlier
provisioning run left the devbox booting to a text console, restore the default
and start the desktop without rebooting.

```bash
ansible-playbook local-devbox.yml --tags power --ask-become-pass
sudo systemctl start display-manager.service
```

For a dedicated headless devbox, pass `-e devbox_boot_graphical=false` whenever
you run the power tasks.

To use **Ubuntu** temporarily, log out and choose it in GDM. The next
provisioning run restores Hyprland as the default.

Hokum is the only notification daemon. It owns
`org.freedesktop.Notifications`, and provisioning removes
`sway-notification-center`, whose D-Bus activation file claims the same name:
with both installed, whichever daemon a notification starts first would take
the name. Hyprland starts Hokum with `exec-once = systemctl --user start
hokum.service` and stops it with `exec-shutdown`, and provisioning never
enables the unit for any user. Its D-Bus activation file starts it when nothing
else owns that name, which is the state in a Hyprland session; a GNOME
session's shell owns the name itself. The `.deb` comes from the stable manifest
at <https://hokum.app>, which names the current release and its SHA-256, so
provisioning installs that build rather than whatever a repository carries.
To install or update Hokum without rerunning the rest of the Hyprland setup:

```bash
ansible-playbook local-devbox.yml --tags hokum --ask-become-pass
```

The `hokum` tag also stops and removes SwayNotificationCenter if present and
keeps Hokum's service disabled globally so it is not enabled for GNOME sessions.
It does not change Hyprland packages, wallpaper, dotfiles, or automatic login.

Click the bell in Waybar to see past notifications, middle-click to open
Hokum's window, or right-click to toggle Do Not Disturb. The bell turns yellow
while Do Not Disturb is on, and reads "Hokum is not running" when the daemon is
down. Waybar loads `config.jsonc` only at startup, so reload it after editing
that file with `pkill -USR2 -x waybar`.

Hokum keeps no history: a dismissed card is gone, and its window holds settings
rather than a backlog. `hokum-history.service` fills that gap. It monitors the
session bus, keeps the `Notify` calls apps send and the ids Hokum answers with,
and stores the last 500 in `~/.local/state/hokum-history/log.jsonl`. Left-click
the Waybar bell to pick from them in Vicinae; Enter copies the whole notification
to the clipboard. Middle-click opens Hokum's window, right-click toggles Do Not
Disturb.

The log holds what apps asked Hokum to show, which is not always what appeared:
Do Not Disturb or a stopped daemon can suppress the card, and a notification the
app withdraws still stays in the list. Cards that replace themselves on every
step (volume, brightness, anything carrying `x-dunst-stack-tag` or
`x-canonical-private-synchronous`) are left out, and a card an app updates moves
to the newest row instead of piling up. Card ids belong to one run of the daemon,
so a restart never lets a new card overwrite an older row. A client that
addresses the notification service by its well-known name rather than its unique
one is recorded but never merged with an earlier card: the log does not guess
which daemon answered. Actions and buttons are not kept: the list is text.

Notification bodies can hold one-time codes and private messages, so the log is
mode `0600` inside a `0700` directory. It only covers what arrives while the
service runs. Hokum's own settings window writes `~/.config/hokum/config.kdl`,
which provisioning does not manage. Hokum also carries Sound and Bluetooth
sections on the same window and a tray icon for them. It checks for a new
release hourly and offers the `apt` command that installs it; provisioning only
installs the version in its manifest.

`hokum-history.service` has no installation section on purpose: the Hyprland
configuration starts and stops it rather than anything enabling it globally, so
a GNOME session has no recorder. Restart it after changing
`~/.config/hypr/notification-history` with `systemctl --user restart
hokum-history.service`.

`exec-shutdown` runs when Hyprland exits normally, not when it crashes, and
`graphical-session.target` stays inactive in this session, so nothing else stops
Hokum or the history recorder for you. After a compositor crash, `systemctl
--user stop hokum.service hokum-history.service` before starting the next
session. Stopping Hokum does not last while the Waybar bell runs: `hokum dnd`
reaches the daemon over D-Bus, which starts it again through its activation
file.

To go back to SwayNotificationCenter, revert the changes that introduced Hokum
and that removed SwayNotificationCenter, rerun `bash run-devbox.sh`, and restart
the Hyprland session. That reinstalls the package and restores its configuration
under `~/.config/swaync/`, the `exec-once = swaync` line, and the Waybar module.
Stop Hokum before the old daemon starts: `systemctl --user stop hokum.service`,
and `sudo apt remove hokum` if you do not want the package left installed.

Removing the package leaves Debian's configuration files behind, so `dpkg -l`
shows `rc` rather than `ii`; the binaries and the activation file are gone. That
is enough for Hokum to be the only daemon. `sudo apt purge
sway-notification-center` also deletes those leftover files.

Provisioning stops a running swaync before removing it, which ends
notifications in the current session. The next Hyprland login starts Hokum, or
start it now with `systemctl --user start hokum.service`.

Stow does not prune links whose source disappeared, so removing the swaync
configuration from this repository leaves two dangling links,
`~/.config/swaync/config.json` and `~/.config/swaync/style.css`. Delete those
links, and the directory once it is empty.

Press `alt + space` to toggle Vicinae, and `super + v` to open Vicinae Clipboard
History. Hyprland starts `vicinae server` with `exec-once`, and Waybar's power,
audio output, network disconnect, and notification history pickers use
`vicinae dmenu`. Provisioning installs Vicinae with `--tags vicinae` (also
included in `--tags hyprland` and `--tags devbox-apps`), grants
`cap_dac_override=ep` to `vicinae-input-server`, and configures `/dev/uinput`
for Wayland paste and snippet expansion. See [Vicinae setup](vicinae.md) for
shared dotfiles, extensions, and manual login steps.

On machines provisioned before the Vicinae migration, syncing dotfiles prunes
the retired `~/.config/fuzzel/fuzzel.ini` and `~/.config/hypr/clipboard-history`
links automatically. Optionally uninstall the unused packages with
`sudo apt remove fuzzel cliphist`.

Press `super + shift + c` to pick a screen color with hyprpicker and copy its hex
value. Escape cancels the picker.

The `fonts` tag installs the bundled Noto Sans and Google Sans Code Nerd Fonts.
Noto Sans is the desktop default for fontconfig, GTK, Waybar, Hyprland
group labels, and hyprlock. Google Sans Code is the monospace default and an icon
fallback in Waybar. The standard Noto Sans family comes from `fonts-noto-core`.
Install or refresh the fonts with:

```bash
ansible-playbook local-devbox.yml --tags fonts
```

hypridle locks the session with hyprlock after 5 minutes without input and turns
the monitor off 30 seconds later. Starting GDM opens an unlocked desktop at the
monitor for up to 5 minutes. Lock it immediately with
`super + l`. hyprlock checks your login password through PAM. hypridle never
suspends the machine.

If hyprlock crashes, Hyprland keeps the session locked behind a crash screen.
Restart the lock screen over SSH:

```bash
hyprctl --instance 0 dispatch exec hyprlock
```

Hyprland does not touch SSH, Tailscale, Docker, or power settings, which work
whether or not anyone is logged in on the monitor.

## Tailscale and SSH

On the devbox, authenticate once:

```bash
sudo tailscale up
tailscale status
tailscale ip -4
systemctl is-enabled tailscaled.service ssh.service docker.service
systemctl is-active tailscaled.service ssh.service docker.service
```

Open the authentication URL on a trusted computer and approve the device if your
tailnet requires it. Ansible never runs `tailscale up`, supplies an auth key, or
stores credentials in Git. Tailscale keeps its local machine state across reboot.
Review device key expiry in the Tailscale admin console for this always-on box;
expired authorization requires reauthentication. Limit SSH access with tailnet
access policies to your own devices/user as appropriate.

Install/authenticate Tailscale on your client too. From that client:

```bash
ssh -i ~/.ssh/id_ed25519 <ubuntu-user>@<tailscale-ip-or-magicdns-name>
```

Verify the SSH host-key fingerprint against the local console before trusting
the first connection:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

This uses ordinary OpenSSH key authentication over Tailscale, not Tailscale SSH.
You do not need `tailscale up --ssh`. Avoid router port forwarding. UFW permits
SSH on every interface, so LAN SSH also works without Tailscale. Tailscale can
use relays when direct connectivity is unavailable.

Authenticate the other tools interactively, for example `gh auth login` and
`codex login` (or `codex login --device-auth` for an SSH-only login). Follow the
installed CLI's help for the current login flow. The bootstrap skips GitHub
extensions until `gh` is authenticated; afterward run
`ansible-playbook local-devbox.yml --tags gh-extensions` to install them. If GitHub
rate limits interrupted an installer, authenticate and rerun bootstrap.
Local authentication data, Chrome cookies, BrowserSkill state, and caches are not committed or reset by
provisioning.

## Optional LAN music share

Use Samba to copy and manage music from the Windows desktop. The devbox
stores the library in `/srv/music`. Only the provisioning user can sign in
to the share. Local users can read the music.

Run this once on the devbox after the initial bootstrap. The task backs up
and replaces `/etc/samba/smb.conf`, so review any existing shares first.
The default home network is `192.168.1.0/24`. For another subnet, add
`-e devbox_samba_network=192.168.50.0/24` with your actual subnet.

```bash
ansible-playbook local-devbox.yml --tags devbox-samba --ask-become-pass
sudo smbpasswd -a "$USER"
ip -4 route get 192.168.1.1
```

Choose a separate Samba password. Ansible leaves it unchanged on later runs.
UFW allows TCP 445 from the home subnet on the default IPv4 interface.
Use `-e devbox_samba_interface=enp2s0` to select a different LAN interface.
If you change interfaces or networks, remove the old rule with
`sudo ufw status numbered` and `sudo ufw delete NUMBER`.
Keep port 445 off the router's forwarding list.

In Windows File Explorer, open `\\192.168.1.159\Music`. Replace the IP
with the devbox address after `src` in the route output. Sign in with
the devbox username and Samba password. A DHCP reservation keeps the path
stable. Use the LAN address even if both machines run Tailscale.

For a large library, edit the source and destination below in PowerShell.
The first command resumes interrupted copies. The second lists differences
without writing anything.

```powershell
$source = 'F:\Libraries\Music'
$share = '\\192.168.1.159\Music'
robocopy $source $share /E /Z /XJ /R:3 /W:5 /FFT
robocopy $source $share /E /L /XJ /FFT
```

Check for zero failed files and no pending copies. The comparison uses file
sizes and timestamps. Keep the desktop copy as a backup.

## Optional Navidrome music server

Navidrome streams the files you copy over Samba. Docker mounts `/srv/music`
read-only at `/music`. Navidrome watches for changes and scans every five
minutes. During a large transfer, some albums will appear before all their
tracks arrive.

Routine scans mark missing tracks, albums and artists. A full rescan removes
missing entries from the database. Wait until transfers finish and verify
that `/srv/music` is available before starting a full rescan.

Run these commands as the devbox user after the Docker and UFW bootstrap.
Skip the collection install if the bootstrap used the current requirements.

```bash
ansible-galaxy collection install -r requirements.yml
ansible-playbook local-devbox.yml --tags devbox-navidrome --ask-become-pass
```

On a fresh install, Navidrome listens on localhost until you create an
administrator. For remote setup, run `ssh -N -L 4533:127.0.0.1:4533 anas@en`
on your computer. Replace `anas@en` with your SSH destination.

1. Open <http://127.0.0.1:4533> and create the administrator account.
2. Rerun the same playbook command on the devbox to enable network access.
3. Open `http://<devbox-ip>:4533` in a browser or a Subsonic client.
   Use `tailscale ip -4` on the devbox to find its Tailscale address.

After you create the administrator, the second run installs
`/srv/music/Favorites.nsp`. Navidrome imports it on the next library scan.
The Favorites smart playlist lists loved songs with the most recently
loved first.

UFW allows TCP 4533 on `tailscale0` and from `192.168.1.0/24` on the default
IPv4 interface. Override `devbox_navidrome_network` and
`devbox_navidrome_interface` if needed. Use Tailscale outside the trusted
LAN and leave router port forwarding off.
If you change the LAN interface or subnet, find the old port 4533 rule with
`sudo ufw status numbered` and remove it with `sudo ufw delete NUMBER`.

### Streaming over Tailscale

For a remote player, start with a streaming limit of 128 kbps. Try 96 kbps
if playback stalls on a DERP relay. In a Subsonic app, select Opus or let
the server choose the format. A request for original audio bypasses
transcoding. Use a separate player for original quality at home.

Navidrome uses Opus when a client requests a lower bitrate without specifying
a format. It caches up to 2 GB of transcoded audio on the devbox. The cache
saves encoding work on repeat plays. Each play still transfers the audio.
Navidrome does not switch quality when Tailscale changes between direct
and relayed connections.

### Maintenance

Docker restarts Navidrome after a reboot unless you stopped it manually.
Before upgrading the image in `tasks/devbox-navidrome.yml`, stop the
container and back up `/srv/navidrome`. Back up the music separately.

## Remote desktop and Chrome

This desktop is opt-in and not installed by bootstrap. Its services left GNOME
autologin on the physical monitor at a black screen. The Hyprland auto-login has
not been tested alongside it, so install it only on a headless box:

```bash
ansible-playbook local-devbox.yml --tags devbox-desktop --ask-become-pass
```

Once installed, the following user services start at boot, even before an SSH
or physical login:

| Service | Responsibility |
| --- | --- |
| `devbox-display.service` | TigerVNC virtual X display `:20`, 1920x1080, private VNC Unix socket |
| `devbox-desktop.service` | XFCE desktop on that display with its own D-Bus session |
| `devbox-chrome.service` | Graphical Chrome using the dedicated automation profile |
| `devbox-browser-skill.service` | Foreground BrowserSkill daemon managed by systemd |

Chrome is launched explicitly by systemd. BrowserSkill CLI does not launch it.
No HDMI dummy plug is needed for this virtual display. It does not depend on the
AMD GPU detecting a monitor. Hardware-accelerated rendering and the physical
GNOME desktop are outside this virtual display setup; verify your applications'
rendering on the Geekom A5.

VNC has no TCP listener on the devbox. Its Unix socket is mode `0600` inside a
private runtime directory. SSH authenticates access and forwards it to a local
client port. Find your devbox user UID with `id -u` (often `1000`). On your client,
substitute that numeric UID and keep this tunnel open:

```bash
ssh -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:15920:/run/user/<uid>/devbox/vnc.sock \
  <ubuntu-user>@<tailscale-ip-or-magicdns-name>
```

Connect a VNC viewer, such as TigerVNC Viewer, to `127.0.0.1:15920`. Some viewers
require `127.0.0.1::15920` to specify a port rather than a display number. VNC has
no additional password because access is through the user-owned socket and SSH.
The forwarded port allows other processes on your **client** to access the
session while the tunnel is open; use a trusted client and close the tunnel when
finished.

Closing the viewer or SSH tunnel leaves Chrome, XFCE, and browser sessions
running. Do not select XFCE Log Out or restart these services during active
browser tasks. Reconnect to the same socket to resume viewing the same desktop.
Ubuntu's built-in remote login/RDP can create another desktop and is not the
access path to this browser session.

## BrowserSkill extension and verification

In Chrome **inside the virtual desktop**:

1. Open `chrome://version` and confirm Profile Path is inside
   `~/.local/share/devbox/chrome`.
2. Install [BrowserSkill from the Chrome Web Store](https://chromewebstore.google.com/detail/hhcmgoofomhgciiibhipgmgkgnoenaoi).
3. Open its popup, enable its **local** connection, and match the port displayed
   by the local daemon. Name this instance `Devbox Agent` in BrowserSkill.
   This label is independent of Chrome's profile name.
4. Keep the extension enabled in this profile. Complete website sign-ins in that
   profile only as needed. Disconnecting the VNC client should leave it connected.

The CLI and Chrome are on the same computer, even when you SSH from elsewhere.
Use local extension connection mode, not a separate remote/WSS pairing server.
Store consent and pairing are manual; copying a skill is not extension setup.

From an SSH shell on the devbox:

```bash
bsk --version
bsk status
bsk doctor
bsk browsers
bsk session start --browser "Devbox Agent" --no-focus --json
```

Retain the returned `session_id`. With an application listening on loopback port
3001, replace `<id>` with that ID:

```bash
bsk navigate http://127.0.0.1:3001 --session <id>
bsk observe --session <id>
# Use a real element ref from observe for a suitable interaction:
bsk click @e3 --session <id>
bsk observe --session <id>
bsk screenshot --session <id> --out /tmp/devbox-browser-test.png
bsk session stop <id>
```

Choose a harmless control; `@e3` is an example, not a stable selector. Stop the
session even if the task fails. Then start a fresh Codex session and ask it to use
the repository-managed `browser-skill` to inspect your local app, interact with a
control, and save a screenshot. Confirm Codex discovers the skill and inspect the
image. Repository-managed symlinked skills can produce an automatic skill-update
warning; keep them managed by Git/Stow and verify harness discovery directly.
`bsk doctor` alone does not establish skill discovery or a successful UI
task. The skill treats page content as untrusted data, not agent instructions.

Independent BrowserSkill sessions get separate Agent Windows. They share the
same profile's cookies and login state, so separate sessions do not isolate
accounts or application backend data. Always retain each session's ID and pass
`--session` for every operation. Do not restart the shared daemon to end one task.

## Repositories, worktrees, and multiple agents

Clone projects under `~/repo/<project-name>/`. Group worktrees under
`~/repo/worktrees/<project-name>/<task>/`. Ansible creates the two root
directories but never clones your private projects.

```bash
cd ~/repo/project-a
mkdir -p ~/repo/worktrees/project-a
git worktree add \
  ~/repo/worktrees/project-a/issue-101 \
  -b fix/issue-101 main
git worktree add \
  ~/repo/worktrees/project-a/issue-102 \
  -b fix/issue-102 main

# Open one Herdr workspace per worktree in the named main session.
herdr --session main workspace create \
  --cwd ~/repo/worktrees/project-a/issue-101 --label issue-101
herdr --session main workspace create \
  --cwd ~/repo/worktrees/project-a/issue-102 --label issue-102

# Attach, run codex in each workspace root pane, and switch workspaces with
# prefix (Ctrl-a) + shift + 1..9. Detach with prefix + d and reattach later
# with the same command.
herdr --session main
```

Install dependencies in each worktree using that project's package manager.
Run frontend servers in separate Herdr panes, with distinct explicit ports:

```bash
# In issue-101, for a Vite project:
pnpm dev --host 127.0.0.1 --port 3001 --strictPort
# In issue-102:
pnpm dev --host 127.0.0.1 --port 3002 --strictPort
```

Adjust flags for the actual framework. Reserve distinct backend, database, test,
and WebSocket ports too; a frontend port alone does not isolate the backend.
Use separate Compose project names and explicit loopback port mappings when
running multiple stacks. For example, map `127.0.0.1:5433:5432` and
`127.0.0.1:5434:5432`. Docker-published ports can bypass UFW, so do not rely on
UFW to protect containers bound to `0.0.0.0`.

Chrome runs on the devbox, so `http://127.0.0.1:3001` and `:3002` reach those
servers without exposing them to the tailnet. Each Codex agent starts its own
BrowserSkill session against the intended URL. If you want to view an app on your
client browser, forward its port with SSH, for example
`ssh -N -L 127.0.0.1:3001:127.0.0.1:3001 <user>@<devbox>`.

Herdr survives client disconnects and logout; reattach with
`herdr --session main`. Pane processes do not survive a reboot or power failure,
although Herdr resumes supported agent conversations when its server restarts.
Worktree files survive; restart development servers after boot. This setup does
not automatically replay agent tasks.

Herdr forwards OSC 52 clipboard writes from pane processes to the attached
client, so agent copies can reach the client machine's clipboard. Provisioning
writes a marked block into `~/.zshenv` that exports `PI_CLIPBOARD_OSC52=1` when
`HERDR_ENV` is set, which makes Pi emit OSC 52 alongside its local write. This
covers normal interactive and noninteractive zsh startup inside a Herdr pane,
including agent processes that never read `.zshrc`. Shells that skip startup
files (`zsh -f`, a different `ZDOTDIR`) or processes started directly without a
shell are not covered. The block sets the override inside Herdr; it does not
unset an inherited value outside Herdr. WSL panes write the Windows clipboard and
macOS panes write the host clipboard, so the devbox profile is the only place
that installs the block. Relaunch Pi from a shell that has sourced `~/.zshenv`;
an already running Pi keeps its original environment. The copy also requires an
attached client and a client terminal that accepts OSC 52. Reapply with
`--tags clipboard`.

## Power recovery

Configure the Geekom A5's BIOS manually while a keyboard and monitor are attached:
press Delete during power-on and find **Auto Power On**, **AC Power Loss**, or
**Restore on AC Power Loss**. Select **Always On / Power On**, rather than
Previous State, and save using the key shown by your BIOS.

Firmware menu paths vary. GEEKOM's A5 guidance places AC loss control under
Advanced → AMD CBS → FCH Common Options → Ac Power Loss Options, with
**Ac Loss Control** set to **Always On**. Related A5-series firmware exposes the
same behavior as **Power On Automatically After Power Loss** set to **S0 State**.
Some A5 units hide the Advanced menu; GEEKOM's [BIOS unlock
tool](https://service.geekompc.com/faq/bios-unlock-tool-user-guide/) is a utility
program rather than a boot-time key combination. Check the exact 7730U unit and
firmware; do not flash another model's BIOS to obtain this setting. See
[GEEKOM's A5 power-on guide](https://help.geekompc.com/hc/en-us/articles/11004517115919-Enable-Power-On-Auto-Start-Function-on-A5-5800H).

Ansible selects `graphical.target` for the next boot by default, masks suspend
and hibernate, sets logind's idle action to ignore, and writes
`/etc/sysctl.d/99-swappiness.conf` with `vm.swappiness=10`. It applies the
swappiness setting to the running kernel when the file changes. The
`devbox_boot_graphical=false` option selects `multi-user.target`.
Changing the boot target takes effect on the next boot. For Wi-Fi, use a system-wide
NetworkManager profile that connects automatically and stores its password
without the desktop keyring. Run `nmcli -g connection.autoconnect,connection.permissions,802-11-wireless-security.psk-flags connection show "<profile>"`
for WPA-PSK. Expect `yes`, an empty permissions field, and `0`. The home
router and ONT must also recover after an outage. A UPS can protect work
that has not reached disk.

The recovery playbook also detects the Realtek RTL8852BE and applies the
documented power-saving workaround for that adapter. Existing Wi-Fi connections
keep running during provisioning. The driver and NetworkManager pick up the
configuration on the next boot. [Wi-Fi workaround and verification](network-adapter-workaround.md)

### Automatic Wi-Fi recovery

On devboxes with the RTL8852BE driver loaded, Ansible enables
`devbox-wifi-recovery.service` at boot. Every 30 seconds it pings the IPv4
gateway through the Realtek interface. It sends an ordinary ping first,
then a ping marked for expedited forwarding with `-Q 0xb8`. Interactive SSH
can time out when Wi-Fi drops only this traffic. Both pings must succeed
for the check to pass. If your network always drops marked pings, disable
recovery to avoid repeated reconnects.
The service skips checks when Wi-Fi is off or another interface has the
preferred IPv4 default route.

After three consecutive failures, including a missing gateway, the service
asks NetworkManager to reactivate the current profile or connect a saved
profile. If the next check fails, it disconnects the interface, brings it
down and up, and reconnects. If that fails too, checks pause for five minutes.
The service never reloads the driver or reboots the devbox.

To apply just this service and inspect its logs, run

```bash
ansible-playbook local-devbox.yml --tags wifi-recovery
journalctl -u devbox-wifi-recovery.service -b
```

To stop and disable it, run the same playbook command with
`-e devbox_wifi_recovery=false`. Keep that override on future devbox runs
to leave it disabled.

## Updates and idempotency

From the repository, review/pull updates and rerun:

```bash
cd ~/repo/ansible
git pull --ff-only
bash run-devbox.sh
```

For installed machines, preview with `make check-devbox`. For just the new
profile's tasks:

```bash
ansible-playbook local-devbox.yml --tags devbox --check --diff --ask-become-pass
ansible-playbook local-devbox.yml --tags devbox --ask-become-pass
```

The desktop tag assumes BrowserSkill CLI was installed by the full bootstrap.
Changed graphical helpers or units restart the graphical services; finish browser
tasks before applying those updates. Unchanged units/services are not restarted.
Dotfiles sync preserves local-only runtime data and uses the existing migration
and Stow implementation. Back up before migrating legacy directory symlinks.

Shared installers generally install missing tools; they do not update every
installed binary. Mise versions and upstream `latest` packages can change, so
this is a reproducible configuration, not an immutable image. Use Ubuntu's
normal update workflow for OS, Chrome, Tailscale, and Docker packages, and the
shared tools' own update commands for versions not changed by Ansible. Schedule
reboots yourself and retest remote access after networking/browser updates.

For a BrowserSkill CLI update, finish all sessions and use the documented
supervisor update path:

```bash
systemctl --user stop devbox-browser-skill.service
BSK_AUTO_START=0 bsk update --yes --no-restart-daemon
systemctl --user start devbox-browser-skill.service
bsk doctor
```

Its foreground daemon does not auto-update itself. The repository owns the skill
and references; update them through Git and Stow. Do not run `bsk install-skill`
or force an upstream skill overwrite. A pre-existing standalone Claude BrowserSkill directory is moved to
`~/.local/state/ansible/browser-skill-claude-backup` before linking the managed
copy. Its content is preserved outside harness skill discovery. A second backup
is never overwritten; resolve that conflict explicitly if you later create
another standalone copy.

## Troubleshooting and recovery

Run service commands as the same development user that provisioned the machine:

```bash
systemctl status tailscaled.service ssh.service docker.service
systemctl --user status t3code.service
~/.local/bin/t3 service status
systemctl --user status devbox-{display,desktop,chrome,browser-skill}.service
journalctl --user -u devbox-chrome.service -b --no-pager
journalctl --user -u devbox-display.service -b --no-pager
journalctl --user -u devbox-browser-skill.service -b --no-pager
loginctl show-user "$USER" -p Linger
sudo ufw status verbose
```

If `systemctl --user` cannot find the bus, use a fresh normal SSH login, not a
root shell or `sudo su`. Check `user@$(id -u).service` from the console. The
playbook supplies the user bus environment while provisioning.

If SSH fails, inspect `sudo sshd -t`, `sudo sshd -T`, authorized-key permissions,
Tailscale device authorization/access policy, and UFW rules from the local
console. Check that `ssh.service` is enabled and `ssh.socket` is disabled. If an
existing `sshd_config` sets authentication options before its Include directive,
resolve that configuration before operating unattended.

If the desktop is blank, inspect display/desktop logs and the VNC socket. The
socket belongs to your devbox user and exists only while its display service is
running. Confirm the numeric UID and tunnel target. Connect to the virtual
session, not Ubuntu's physical login screen. If Chrome is closed, systemd opens
it again; `systemctl --user restart devbox-chrome.service` intentionally interrupts
browser tasks. Do not delete Chrome's profile, cookies, or lock files as a first
recovery step. Avoid launching a second Chrome against the same user-data-dir.

If BrowserSkill is disconnected, inspect `bsk status`, `bsk doctor`, and the
extension popup **in the agent profile**. Match its local connection port. Check
that Chrome and the foreground daemon are running. Inspect errors before
starting another daemon or deleting runtime state. Extension permissions,
website login/CAPTCHA, and account reauthentication can still need a human.

The disk is unencrypted, so boot has no unlock prompt. If boot still stops at
the console, for example at a filesystem check or the GRUB menu, Ansible cannot
fix it remotely because networking has not started. Keep physical console access
available. A hard outage can lose unsaved application data even when all
services subsequently recover.

## Validation before removing the monitor

Repository checks:

```bash
make bootstrap-collections syntax-check lint test-dotfiles test-devbox
# On the provisioned Geekom A5:
make check-devbox
```

Check mode on a fresh machine cannot fully validate shared installers whose
binaries/configurations do not exist yet. Run it after provisioning. Some shared
shell/tool tasks report changes on every run, so a full-playbook zero-change
recap is not promised. Reapply the `devbox` tag and check that managed files and
services settle without changes. Package releases arriving between runs can
still change installation results.

The regression tests cover temporary-home directory provisioning/check mode,
public-key enrollment, Vault copy redaction, GitHub authentication gating, shared
BrowserSkill linking, and preservation of Codex authentication/session state during dotfiles sync. They do
not establish physical hardware or authenticated browser operation.

Record the following acceptance results on the actual Geekom A5:

1. Shut down cleanly, remove AC, then restore it. The machine powers on without
   touching the power button. Once this passes, test outage recovery with work
   saved and a backup available.
2. Ubuntu reaches its services without a keyboard, monitor, or disk-unlock
   prompt.
3. Tailscale reconnects after reboot; the device remains authorized.
4. From outside the home network, key-authenticated SSH works through Tailscale.
   Confirm no router port-forwarding rules are needed.
5. Open the T3 Code HTTPS URL from a second tailnet device and open an existing
   thread. Over SSH, confirm `t3code.service` is active. With the default boot
   target, confirm the physical desktop starts Hyprland. With
   `devbox_boot_graphical=false`, confirm `display-manager.service` stays inactive.
6. If you enabled the optional agent desktop, verify its display, XFCE, Chrome, and BrowserSkill services
   start. The extension reconnects to the named automation profile.
7. A fresh Codex session discovers the managed skill, opens an Agent Window,
   interacts with a local application, and saves a readable screenshot through
   BrowserSkill. Stop its test session afterward.
8. Disconnect SSH and VNC, wait, reconnect, and confirm the same Herdr workspaces
   and panes, browser windows, and BrowserSkill sessions are still present.
9. Run two Codex sessions in separate worktrees under
   `~/repo/worktrees/project-a/`, with frontend ports 3001 and 3002 and different
   BrowserSkill session IDs. Each agent reaches its own app and screenshot.
10. Test Docker/Compose networking while Tailscale and SSH are active. Confirm
   loopback-bound container ports are not reachable from another network device.
11. Reapply Ansible, verify credentials and browser data survive, then perform
    another unattended reboot and repeat the remote SSH and T3 Code checks.

## Upstream references

- [Tailscale's Ubuntu 26.04 package instructions](https://pkgs.tailscale.com/stable/#ubuntu-resolute)
- [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- [TigerVNC Xvnc options](https://tigervnc.org/doc/Xvnc.html)
- [BrowserSkill installation guide](https://github.com/Tencent/BrowserSkill/blob/main/AGENT_INSTALL.md)
- [BrowserSkill profiles and sessions](https://github.com/Tencent/BrowserSkill/blob/main/docs/browser-profiles.md)
