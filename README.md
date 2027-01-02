# Personal development environment setup

Ansible playbooks for bootstrapping and maintaining a personal setup on:

- WSL and Linux (`local-linux.yml`)
- macOS (`local-macos.yml`)
- Dedicated Ubuntu Desktop 26.04 LTS devbox (`local-devbox.yml`)

## Quick start

Read [PREREQUISITES.md](PREREQUISITES.md) before setting up a new Windows/WSL 2 or macOS machine. For the dedicated Geekom A5 devbox, follow [docs/devbox.md](docs/devbox.md), which covers manual authentication and reboot checks. Repositories live under `~/repo/` and worktrees under `~/repo/worktrees/<project-name>/`.

Run the bootstrap script for your platform:

- Linux and WSL: `bash run-linux.sh`
- macOS: `bash run-macos.sh`
- Devbox: `bash run-devbox.sh` or `make setup-devbox`

Each script installs Ansible if it is missing, installs required collections from `requirements.yml`, and runs the matching playbook.

## Common commands

Sync dotfiles:

- Linux: `make sync-dotfiles-linux`
- macOS: `make sync-dotfiles-macos`
- Windows, from WSL: `make sync-dotfiles-windows`

Run targeted playbook tasks:

- Linux dotfiles only: `ansible-playbook -i localhost, local-linux.yml --tags "dotfiles" --ask-become-pass`
- macOS dotfiles only: `ansible-playbook -i localhost, local-macos.yml --tags "dotfiles" --ask-become-pass`
- Skip SSH copy tasks: add `--skip-tags "ssh"`

Rerunning any tool's install tag checks for updates. See [docs/tool-upgrades.md](docs/tool-upgrades.md) for package manager and version-pinning behavior.

### Optional WSL components

`run-linux.sh` leaves these WSL components disabled by default. Enable them with environment variables:

| Variable | Effect | Details |
| --- | --- | --- |
| `INSTALL_OPENSSH_SERVER_WSL=true` | Installs `openssh-server`, enables `ssh.socket`, and checks port 22 | [Hyper-V firewall rules](PREREQUISITES.md#allow-through-hyper-v-firewall) |
| `INSTALL_T3_WSL=true` | Installs or updates T3 Code nightly on port 3775 with LAN access enabled, for example `INSTALL_T3_WSL=true bash run-linux.sh --tags t3code` | [docs/t3-wsl.md](docs/t3-wsl.md) |
| `INSTALL_CUDA_WSL=true` | Installs or updates the default CUDA 13.3 toolkit release line without a Linux NVIDIA driver | [WSL prerequisites](PREREQUISITES.md#wsl-notes) |

## Validation

Run these checks before applying larger changes:

- Collections and static checks: `make bootstrap-collections`, `make syntax-check`, `make lint` (`ansible-lint` runs through `uvx`)
- Dry runs: `make check-linux`, `make check-macos`, `make check-devbox`
- Regression tests: `make test-dotfiles test-devbox test-tool-upgrades`
- Combined validation bundles: `make validate-linux`, `make validate-macos`, `make validate-devbox`

## Security

- Do not commit private keys or local secrets.
- SSH key copying is opt-in through the `ssh` tag and skipped by the bootstrap scripts.
- To provide a custom key path, set `export ANSIBLE_SOURCE_SSH_KEY="$HOME/.ssh/id_ed25519"`. If that path does not exist, the SSH copy step skips with a warning.

## Repository structure

- `local-linux.yml`, `local-macos.yml`, `local-devbox.yml`: main playbooks
- `tasks/`: modular Ansible task files
- `dotfiles/`: managed dotfiles and agent skills
- `docs/`: platform and tool documentation
- `Makefile`: validation, test, and sync targets

## Documentation

- [PREREQUISITES.md](PREREQUISITES.md): new machine setup for Windows/WSL 2 and macOS, Hyper-V firewall rules, and Ubuntu upgrades
- [docs/devbox.md](docs/devbox.md): dedicated Ubuntu Desktop 26.04 LTS devbox setup and acceptance tests
- [docs/dotfiles.md](docs/dotfiles.md): dotfile sync targets, Stow behavior, agent skills mirroring and pruning, and T3 Code config merging
- [docs/tool-upgrades.md](docs/tool-upgrades.md): rerunning tags to update tools, package manager rules, and pinned versions
- [docs/rex.md](docs/rex.md): Rex configuration sync, Tailscale access, shortcuts, and themes
- [docs/vicinae.md](docs/vicinae.md): cross-machine Vicinae launcher setup, extensions, and manual steps
- [docs/t3-wsl.md](docs/t3-wsl.md): standalone T3 Code service on WSL, LAN access, and Tailscale Serve
- [docs/network-adapter-workaround.md](docs/network-adapter-workaround.md): GEEKOM A5 RTL8852BE Wi-Fi workaround
- WSL setup reference: https://learn.microsoft.com/en-us/windows/wsl/install
