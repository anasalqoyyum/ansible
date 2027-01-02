# Rex setup

This guide covers syncing Rex configuration across Linux, macOS, and Windows, enabling Tailscale remote access, and configuring shells, shortcuts, and themes.

## Configuration sync

Edit `dotfiles/rex/.config/rex/init.lua` and run the dotfile sync target for each machine. Stow links the file to `~/.config/rex/init.lua` on Linux and macOS. Windows sync copies it to `%APPDATA%\rex\init.lua`.

After syncing, validate and reload the configuration on the host:

```bash
rex config check
rex config reload
```

Client settings stay local to each machine.

### Pulling Windows edits back to the repository

After editing `%APPDATA%\rex\init.lua` on Windows, run this target from the repository in WSL:

```bash
make sync-rex-windows
```

This command replaces only `dotfiles/rex/.config/rex/init.lua` and leaves themes and client settings alone. Review any local edits to that file first. Set `WINDOWS_USER` if automatic Windows user detection fails.

## Tailscale remote access

To serve Rex over Tailscale with access limited to your own account, open Rex on Windows with Client Remote Control enabled and run this target in WSL:

```bash
make enable-rex-tailscale-windows
```

The target uses the Windows computer name as the client label. For a custom label, list clients with `rex.exe client ls` and pass `REX_CLIENT=<label>` to `make`.

Sign in on each new machine, and run `rex.exe server status` to view the sign-in link or connection status. Normal dotfile sync leaves Tailscale settings alone and never copies the node identity.

## Devbox Linux server

The Ubuntu devbox playbook installs Rex from the official Superlogical APT repository (using the `preview` channel by default, override with `-e rex_channel=stable`) and pins `rex` above Ubuntu's unrelated Perl `rex` package.

Provision or update only the Rex server on the devbox:

```bash
ansible-playbook local-devbox.yml --tags rex-server --ask-become-pass
```

The task configures the personal `rex.service` and `rex.socket` user units with drop-ins in `~/.config/systemd/user/rex.service.d/10-devbox.conf` and `~/.config/systemd/user/rex.socket.d/10-devbox.conf`, enables user lingering, and exposes `tailnet-serve://%t/rex/serve.sock` through host Tailscale Serve on HTTPS port `7297` (keeping port `443` free for T3 Code).

From Rex on Windows or macOS, add the devbox as a remote host using its Tailscale Serve URL:

```text
https://<host>.<tailnet>.ts.net:7297
```

On macOS, `tasks/core-brew-setup.yml` installs the `rex-app` Homebrew cask (`/Applications/Rex.app` and `/opt/homebrew/bin/rex`). Use Add Remote Host in `Rex.app` to connect the GUI client, and optionally register the same host for the `rex` CLI (`rex hosts` is CLI-only today):

```bash
rex hosts add en https://<host>.<tailnet>.ts.net:7297 --icon macmini
rex hosts check
```

SSH access (`ssh://<user>@<host>`) also connects to the same personal server. Local Ghostty and Herdr workflows on the devbox are unchanged.

## Windows shells and shortcuts

On Windows, each of these shortcuts opens a tab and moves keyboard focus to it.

- `Ctrl+Shift+1` opens the default WSL distribution in its Linux home directory.
- `Ctrl+A`, then `C` opens WSL on local Windows sessions and the remote server's default shell on remote hosts such as `en`.
- `Ctrl+Shift+2` opens PowerShell 7. Install PowerShell 7 so `pwsh.exe` is on `PATH`.

In Rex on each Windows client, open Settings, then Shells, and set Startup Command to `wsl` so WSL opens by default.

Linux and macOS keep their default shell and shortcuts.

## Tabs, hosts, and pane resizing

- `Ctrl+A`, then `C`: open a new tab.
- `Ctrl+A`, then `1` through `9`: select a tab by number.
- `Ctrl+A`, then `Shift+N`: create a new session on a chosen host (`session.new.on_host`).
- `Ctrl+A`, then `S`: switch hosts (`client.host.switch`).
- Press `Ctrl+A`, then `[` to enter copy mode. This replaces `Ctrl+Shift+M`.
- `Ctrl+A` twice: send `Ctrl+A` to the terminal.
- `Ctrl+A`, then `Shift+R`: start resize mode. Use `H`, `J`, `K`, `L`, or the arrow keys to resize, then press `Esc` to finish.

## Themes

In Rex on each client, use Import Theme File to import `tokyonight_night` and `savy-dark` from `~/.config/ghostty/themes/`. Select `savy-dark` as the dark palette. Import the file again after changing a palette.
