# Updating installed tools

Rerunning a tool's install tag checks for updates instead of stopping when its binary already exists.

```bash
ansible-playbook local-linux.yml --tags "lazygit,fzf,diff-so-fancy" --ask-become-pass
ansible-playbook local-macos.yml --tags "core-brew" --ask-become-pass
```

Tags stay independent. Running `--tags lazygit` does not install or update `fzf` or `diff-so-fancy`.

## Package manager behavior

- Homebrew upgrades listed formulae and casks, including auto-updating casks.
- APT upgrades listed packages to the newest version in their configured repositories, which may lag behind the newest upstream release.
- On Linux, `run-linux.sh` refreshes Ansible through APT on every run.
- Docker's repository is configured for the current Ubuntu release on both WSL and native Linux.
- `mise` upgrades tools within configured version ranges without bumping those ranges or pruning older installations.

## Pinned and opt-in packages

- `hyprpolkitagent` and its patched `hyprtoolkit`, the archived `wslu` package, and the bundled signed `iss-cli` keep their explicit versions.
- CUDA stays on its selected release line. On WSL, the CUDA Toolkit is opt-in. Run `INSTALL_CUDA_WSL=true bash run-linux.sh` to install or update its default 13.3 release line without installing a Linux NVIDIA driver. See the [WSL prerequisites](../PREREQUISITES.md#wsl-notes) for Windows driver requirements and the archived `wslu` dependency.
