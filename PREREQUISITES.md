# Setup Prerequisites

This repository supports three environments:

- Windows through WSL 2 and Ubuntu 24.04 or 26.04 LTS (`local-linux.yml`)
- macOS natively (`local-macos.yml`)
- Native Ubuntu Desktop 26.04 LTS (`local-devbox.yml`), documented in [docs/devbox.md](docs/devbox.md)

WSL is a Windows feature; it is not used on macOS.

## Before starting

- Have reliable internet access. The playbooks download packages, releases, Docker, Rust tools, AI CLIs, and other binaries.
- Use an account with `sudo` access on Linux or administrator access on macOS.
- Back up existing shell and configuration files before running the dotfiles setup on a non-empty machine.
- Clone the repository into the Linux filesystem on WSL, such as `~/src/ansible`, rather than under `/mnt/c`.
- The Linux tasks currently assume an x86_64/AMD64 environment for several downloaded binaries.

## Windows and WSL 2

### 1. Install WSL

Run these commands from **Administrator PowerShell**:

```powershell
wsl --install -d Ubuntu
wsl --update
```

Restart Windows if prompted. Open Ubuntu and create your Linux username and password.

### 2. Clone and run the setup

Git is needed before the repository can be cloned. Inside Ubuntu:

```bash
sudo apt update
sudo apt install -y git

git clone <repository-url> ~/src/ansible
cd ~/src/ansible
bash run-linux.sh
```

`run-linux.sh` installs or upgrades the bootstrap packages and Ansible from the configured APT repositories, installs the required Ansible collections, and runs the Linux playbook. It does not add an Ansible PPA.

The Linux playbook also enables systemd in `/etc/wsl.conf`, installs Docker inside WSL, configures the shell, and installs the repository dotfiles. Restart WSL afterwards from PowerShell so systemd and Docker changes take effect:

```powershell
wsl --shutdown
```

Then reopen Ubuntu.

### WSL notes

- CUDA Toolkit installation is disabled by default because it downloads several gigabytes. Enable it with `INSTALL_CUDA_WSL=true bash run-linux.sh`, or pass `--extra-vars install_cuda_wsl=true` when running the playbook directly. The default is CUDA Toolkit 13.3, with updates within that release line.
- Keep the NVIDIA driver updated on Windows. WSL uses that driver; do not install a Linux NVIDIA driver or the `cuda`/`cuda-drivers` metapackages inside WSL. The driver does not need a matching toolkit version. Install the toolkit when you need `nvcc` or CUDA development libraries, not merely to run applications that already bundle their CUDA runtime.
- The shell's `open()` function uses `wslview` to open Windows applications. Its `wslu` package is discontinued upstream, so the playbook retains the archived 4.1.3 package for this integration. WSL and CUDA do not require `wslu`.
- OpenSSH server installation is disabled by default. Enable it with `INSTALL_OPENSSH_SERVER_WSL=true bash run-linux.sh`, or pass `--extra-vars install_openssh_server_wsl=true` when running the playbook directly. This installs `openssh-server`, enables `ssh.socket`, and verifies that port 22 is listening.
- The playbook installs Docker Engine inside WSL. Decide whether to use that or Docker Desktop integration rather than configuring both unintentionally.
- SSH key copying is skipped by `run-linux.sh`. Configure it separately when needed.
- On Ubuntu 25.10 and later the default `sudo` is `sudo-rs`, whose password prompt breaks Ansible's `become` detection (it fails with `Timed out waiting for become success or become password prompt`). `run-linux.sh` works around this by installing classic sudo and setting `ANSIBLE_BECOME_EXE=sudo.ws`; do the same when running `ansible-playbook` by hand.
- To copy selected configuration to native Windows applications after the WSL setup, run:

```bash
make sync-dotfiles-windows
```

### Allow through Hyper-V firewall

For direct access to WSL services from another machine on the LAN, use mirrored
networking on Windows 11 22H2 or later. Set the following in
`%UserProfile%\.wslconfig` and run `wsl --shutdown` in PowerShell if you change it:

```ini
[wsl2]
networkingMode=mirrored
```

Reopen WSL and confirm `wslinfo --networking-mode` reports `mirrored`.
The Linux playbook checks service availability on loopback, but does not configure
the Windows Hyper-V firewall.

Run the rules for the services you want to expose from Administrator PowerShell.
Replace the example subnet with your trusted LAN subnet, and use your configured
T3 Code port if it differs from 3775.

OpenSSH:

```powershell
New-NetFirewallHyperVRule `
  -Name "WSL-SSH" `
  -DisplayName "WSL SSH" `
  -Direction Inbound `
  -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' `
  -Protocol TCP `
  -LocalPorts 22 `
  -RemoteAddresses '192.168.1.0/24' `
  -Action Allow
```

T3 Code:

```powershell
New-NetFirewallHyperVRule `
  -Name "WSL-T3Code" `
  -DisplayName "WSL T3 Code" `
  -Direction Inbound `
  -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' `
  -Protocol TCP `
  -LocalPorts 3775 `
  -RemoteAddresses '192.168.1.0/24' `
  -Action Allow
```

No WSL restart or port proxy is needed after adding these rules. Use `ipconfig`
in Windows to find its LAN IP. In WSL, verify that SSH is listening on a
non-loopback address with `sudo ss -lntp 'sport = :22'`. If Windows also runs
OpenSSH on port 22, check for a port conflict with
`Get-NetTCPConnection -LocalPort 22 -State Listen` in PowerShell.

From a separate LAN machine, replace `192.168.1.105` with the Windows LAN IP
and `<user>` with the WSL username:

```bash
ssh -o ConnectTimeout=5 "<user>@192.168.1.105"
```

For key authentication, add the client's public key to the WSL user's
`~/.ssh/authorized_keys`. For T3 Code, follow the
[LAN binding and pairing instructions](docs/t3-wsl.md#connect-directly-over-the-lan).
Opening a firewall port does not change an application's listening address.

See [Microsoft's WSL networking documentation](https://learn.microsoft.com/en-us/windows/wsl/networking)
for the Hyper-V firewall and mirrored mode.

### Rerun after upgrading Ubuntu

After upgrading Ubuntu 24.04 to 26.04 LTS and restarting WSL, rerun:

```bash
bash run-linux.sh
```

To also upgrade the CUDA Toolkit to the selected release line:

```bash
INSTALL_CUDA_WSL=true bash run-linux.sh
/usr/local/cuda-13.3/bin/nvcc --version
```

The setup refreshes Ansible through APT and recreates Docker's repository for the current Ubuntu release. With CUDA enabled, it also restores NVIDIA's WSL repository even when the keyring package is already installed. Existing CUDA toolkits are not removed; check any custom `PATH` or `CUDA_HOME` settings that still select an older version.

Additional playbook arguments are forwarded, for example:

```bash
INSTALL_CUDA_WSL=true bash run-linux.sh --tags core,docker,cuda-wsl
```

That command only applies the selected tags. The untagged command also updates tools and syncs dotfiles. Neither command upgrades the Ubuntu release itself.

## macOS

WSL is not required. Use the native macOS setup.

### 1. Install Apple command-line tools

```bash
xcode-select --install
```

This provides Git, which `run-macos.sh` checks before continuing.

### 2. Clone and run the setup

```bash
git clone <repository-url> ~/src/ansible
cd ~/src/ansible
bash run-macos.sh
```

The script installs Homebrew and Ansible if they are missing, installs the required collection, and runs the macOS playbook. The playbook installs a broad set of Homebrew packages, GUI applications, fonts, development tools, and dotfiles, so expect administrator-password prompts and application permission prompts.

## SSH and secrets

The bootstrap scripts intentionally skip SSH key copying. For an existing local key, set its path before running the SSH-tagged playbook:

```bash
export ANSIBLE_SOURCE_SSH_KEY="$HOME/.ssh/id_ed25519"
```

For the repository's vaulted SSH files, use the appropriate Make target and keep the vault password private. Never add an unencrypted private key or other local secrets to the repository.
