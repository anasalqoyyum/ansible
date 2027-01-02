# Personal Development Environment Setup

Ansible playbooks for bootstrapping a personal setup on:

- WSL/Linux (`local-linux.yml`)
- macOS (`local-macos.yml`)
- Dedicated Ubuntu Desktop 26.04 LTS devbox (`local-devbox.yml`)

## Quick Start

- Linux/WSL: `bash run-linux.sh`
- macOS: `bash run-macos.sh`
- Devbox: `bash run-devbox.sh` or `make setup-devbox`

The scripts install Ansible (if missing), install required collections from `requirements.yml`, and run the matching playbook.

## New Machine How-To

For the always-on Geekom A5, follow [docs/devbox.md](docs/devbox.md), including the
manual authentication and reboot acceptance tests. Repositories belong under
`~/repo/` and worktrees under `~/repo/worktrees/<project-name>/`.

Read [PREREQUISITES.md](PREREQUISITES.md) before setting up a new machine.

### Windows + WSL 2

From Administrator PowerShell:

```powershell
wsl --install -d Ubuntu
wsl --update
```

After restarting Windows, open Ubuntu, create your Linux user, then clone and run the setup:

```bash
sudo apt update
sudo apt install -y git
git clone <repository-url> ~/src/ansible
cd ~/src/ansible
bash run-linux.sh
```

Restart WSL afterwards with `wsl --shutdown` from PowerShell.

### macOS

Install the Apple command-line tools, then clone and run the native setup:

```bash
xcode-select --install
git clone <repository-url> ~/src/ansible
cd ~/src/ansible
bash run-macos.sh
```

## Validation Workflow

Run these before applying bigger changes:

- `make bootstrap-collections`
- `make syntax-check`
- `make lint`

The lint target uses `uvx` to run `ansible-lint` without a manual installation.

Optional dry-run checks:

- Linux/WSL: `make check-linux`
- macOS: `make check-macos`
- Provisioned devbox: `make check-devbox`
- Regression tests: `make test-dotfiles test-devbox test-tool-upgrades`

Convenience targets:

- Linux validation bundle: `make validate-linux`
- macOS validation bundle: `make validate-macos`

Optional WSL OpenSSH server setup:

```bash
INSTALL_OPENSSH_SERVER_WSL=true bash run-linux.sh
```

This installs `openssh-server`, enables `ssh.socket`, and verifies that port 22 is listening. It is disabled by default. For direct LAN access in mirrored mode, see [Allow through Hyper-V firewall](PREREQUISITES.md#allow-through-hyper-v-firewall).

Optional standalone T3 Code service on WSL:

```bash
INSTALL_T3_WSL=true bash run-linux.sh --tags t3code
```

This installs or updates to the latest T3 nightly and runs its user service on
port 3775 with LAN access enabled. It removes explicit host overrides so LAN
mode takes effect. Windows Tailscale Serve can still use the loopback endpoint.
See [docs/t3-wsl.md](docs/t3-wsl.md) for direct LAN access, desktop migration,
the Windows Tailscale HTTPS route, pairing, and validation commands.

## Useful Playbook Commands

- Linux dotfiles only: `ansible-playbook -i localhost, local-linux.yml --tags "dotfiles" --ask-become-pass`
- macOS dotfiles only: `ansible-playbook -i localhost, local-macos.yml --tags "dotfiles" --ask-become-pass`
- Skip SSH copy tasks: add `--skip-tags "ssh"`

### Updating installed tools

Rerunning a tool's install tag checks for updates instead of stopping when its
binary already exists. For example:

```bash
ansible-playbook local-linux.yml --tags "lazygit,fzf,diff-so-fancy" --ask-become-pass
ansible-playbook local-macos.yml --tags "core-brew" --ask-become-pass
```

Tags stay independent. `--tags lazygit` does not install or update fzf or
diff-so-fancy. Homebrew upgrades the listed formulae and casks, including
auto-updating casks. APT upgrades listed packages to the newest version in their
configured repositories, not necessarily the newest upstream release. On Linux,
`run-linux.sh` also refreshes Ansible through APT on every run. Docker's repository
is configured for the current Ubuntu release on both WSL and native Linux.

mise upgrades within configured version ranges without bumping them or pruning
older installations. CUDA stays on its selected release line, and the patched
hyprpolkitagent/toolkit, archived wslu package, and bundled signed iss-cli retain
their explicit versions. The WSL CUDA Toolkit remains opt-in. Use
`INSTALL_CUDA_WSL=true bash run-linux.sh` to install or update its default 13.3
release line without installing a Linux NVIDIA driver. See
[the WSL prerequisites](PREREQUISITES.md#wsl-notes) for the Windows driver and
archived `wslu` dependency.

## Security Notes

- Do not commit private keys or local secrets.
- SSH key copy is optional and controlled by tag `ssh`.
- To provide a custom key path, set:

```bash
export ANSIBLE_SOURCE_SSH_KEY="$HOME/.ssh/id_ed25519"
```

If the key source path does not exist, the SSH key copy step is skipped with a warning.

## Repo Structure

- Main playbooks: `local-linux.yml`, `local-macos.yml`
- Tasks: `tasks/*.yml`
- Dotfiles source: `dotfiles/`
- Validation and helper commands: `Makefile`

## Dotfiles sync helpers

- Apply dotfiles on Linux: `make sync-dotfiles-linux`
- Apply dotfiles on macOS: `make sync-dotfiles-macos`
- Copy dotfiles to Windows: `make sync-dotfiles-windows`
- Sync Rex shortcuts back from Windows with `make sync-rex-windows` in WSL.
- Sync Zed config back from Windows: `make sync-zed-windows`
- Sync Vicinae config, shortcuts, and scripts back from Windows: `make sync-vicinae-windows`
- Install Windows Vicinae extensions: `make install-vicinae-extensions-windows` (WSL) or `python utils\install-vicinae-extensions.py` (PowerShell)
- Sync local dotfiles back into this repo: `make copy-local`
- Test sync and migration behavior: `make test-dotfiles`
- Clean `.DS_Store` files: `make clean-dsstore`

### Rex

Edit `dotfiles/rex/.config/rex/init.lua` and run the sync target for each machine.
Stow links it at `~/.config/rex/init.lua` on Linux and macOS. Windows sync
copies it to `%APPDATA%\rex\init.lua`. Run `rex config check` and then
`rex config reload` on the host. Client settings stay local.

After editing `%APPDATA%\rex\init.lua` on Windows, run `make sync-rex-windows`
from this checkout in WSL. It replaces only `dotfiles/rex/.config/rex/init.lua`.
Review any local edits to that file first. The target leaves themes and client
settings alone. Set `WINDOWS_USER` if automatic detection fails.

To serve Rex over Tailscale with access limited to your own account, run
`make enable-rex-tailscale-windows` in WSL with Rex open and Client Remote
Control enabled. The target uses the Windows computer name as the client
label. For a custom label, run `rex.exe client ls` and pass `REX_CLIENT=label`
to make. Sign in on each new machine. Check `rex.exe server status` for
the sign-in link or connection status. Normal dotfile sync leaves Tailscale
alone and never copies the node identity.

On Windows, Ctrl+Shift+1 and Ctrl+A then C open the default WSL distribution in its Linux
home directory. Ctrl+Shift+2 opens PowerShell 7.
Install PowerShell 7 so `pwsh.exe` is on PATH. On each Windows client,
set Settings > Shells > Startup Command to `wsl` to open WSL by default.
Linux and macOS keep their usual shell and shortcuts.

Press Ctrl+A, then C to open a tab or 1 through 9 to select a tab.
Press Ctrl+A twice to send Ctrl+A to the terminal. Shift+R after the prefix
starts resize mode. Use H, J, K, L or the arrow keys, then Esc to finish.

In Rex, use Import Theme File to import `tokyonight_night` and `savy-dark`
from `~/.config/ghostty/themes/` on each client. Select `savy-dark` as the
dark palette. Import again after changing a palette.

See [docs/vicinae.md](docs/vicinae.md) for cross-machine Vicinae setup, extensions, and manual steps.

Linux and macOS use Stow with `--no-folding`. Directories such as `~/.pi/agent`
remain real directories, and only managed files link into `~/.dotfiles`. New auth
files, caches, and sessions stay in your home directory, outside the repo sync.

After rsync, Linux and macOS check links in the home directory and under
top-level paths supplied or retired by Stow packages. Sync unlinks a broken
link only when its target matches `~/.dotfiles/<package>/<same home path>`.
It leaves regular files, directories, and unrelated links alone. Preview the
cleanup with Ansible `--check --tags dotfiles -v`.

Before syncing, the playbook moves local-only entries and known runtime state out
of any legacy Stow directory links. It preserves file permissions and refuses to
overwrite unrelated local files. Check mode previews these moves without changing
files. On this first
migration, entries absent from the repo are kept as local state, including any
previously removed configuration files. Stop apps that write to these directories
before the first sync.

Local `node_modules` under managed code stays in `~/.dotfiles` so imports through
symlinked code still resolve. Rsync protects those dependencies from deletion.
Windows uses file copies rather than Stow. It keeps destination-only files
outside managed skill directories, so clean up other removed repo files manually.

Sync mirrors each repo skill with a top-level `SKILL.md`. It overwrites local
edits and deletes extra files inside those skills, subject to the rsync
exclusions. Local-only skills stay in place.

Linux and macOS mirror skills into `~/.dotfiles/agents/.agents/skills/`.
Run `make copy-local` before syncing to keep local skill updates. Windows
mirrors separate copies into `.agents/skills`, `.claude/skills`, and
`.gemini/config/skills` under the Windows home. Save any edits to those
copies separately before syncing. Windows skips `synced/` in all three.

Claude links to shared skills individually on Linux and macOS. Claude keeps
its cloud skills in `~/.claude/skills/synced/`. If that path still links to
`~/.agents/skills/synced/`, sync moves the directory back into Claude's folder.
`make copy-local` excludes both paths.

On all three platforms, sync records complete skill directories that match the
repo in `~/.local/state/ansible/dotfile-skills.json` under the destination home.
Later syncs remove a recorded skill directory only if the repo no longer has it
and the installed directory still matches what sync recorded. Local-only skills,
locally changed retired skills, and Claude's `synced/` stay in place. The first
sync cannot identify retired skills that were already absent from the repo.
Preview removals with Ansible `--check --tags dotfiles -v` on Linux or macOS, or
`./utils/sync-dotfiles-to-windows.sh --preview-skill-prune` on Windows from WSL.

T3 Code's `keybindings.json` is a shared dotfile. The first sync on Linux or
macOS moves an existing copy to `~/.local/state/ansible/` before linking it.
`settings.json` also holds private and machine-specific values, so sync merges
only the keys in `conf/t3code/settings.json`. The repo wins for those keys, so
change them there rather than in the T3 UI. Entries in `favorites` and
`disabledAgentMcpServers` are added to the machine's own. Removing one from the
repo does not remove it from machines that already have it.

`dotfiles/.sync-exclude` lists runtime paths excluded from both forward sync and
`copy-local`, including Pi credentials, sessions, and caches. This also prevents
old ignored runtime files in the repo directory from being copied back into your
home. New runtime files live outside `~/.dotfiles` and its copy source.

## Reference

- WSL setup docs: https://learn.microsoft.com/en-us/windows/wsl/install
