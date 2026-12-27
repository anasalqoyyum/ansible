# Vicinae setup

Vicinae replaces Raycast on Windows and macOS (`ecologie`), and replaces `fuzzel` and `cliphist` on the Ubuntu devbox (`en`).

## Shared configuration and dotfiles

Vicinae loads imported files before the machine-local `settings.json`. GUI changes only write to the local `settings.json`, so shared preferences stay in `shared.json`.

Managed files in `dotfiles/vicinae/`:

| Repo path | Role | macOS and Linux | Windows |
| --- | --- | --- | --- |
| `dotfiles/vicinae/.config/vicinae/shared.json` | Shared preferences, default favorites, fallbacks, aliases (`cl`, `gpt`), non-secret Bitwarden settings, and disabled commands for `github` and `spotify-player` | Stowed to `~/.config/vicinae/shared.json` | Copied to `%LOCALAPPDATA%\vicinae\config\shared.json` |
| `dotfiles/vicinae/.config/vicinae/settings.macos.json` | macOS seed (`cmd+space` trigger and `audio-device` disabled commands) | Seeded once (`force: false`) to `~/.config/vicinae/settings.json` on Darwin | Unused |
| `dotfiles/vicinae/.config/vicinae/settings.linux.json` | Linux seed (Hyprland owns `Alt+Space`, disables `@tiagem/store.vicinae.coffee:status`) | Seeded once (`force: false`) to `~/.config/vicinae/settings.json` on Linux | Unused |
| `dotfiles/vicinae/.config/vicinae/settings.win.json` | Windows settings backup (`super` trigger, `audio-device` disabled commands, `kill-wsl` alias) | Ignored by Stow | Copied to `%LOCALAPPDATA%\vicinae\config\settings.json` |
| `dotfiles/vicinae/.local/share/vicinae/shortcuts/shortcuts.json` | Shared shortcuts (`ChatGPT`, `Raindrop`, Google, DuckDuckGo, Bing) | Seeded once (`force: false`) to `~/.local/share/vicinae/shortcuts/shortcuts.json` | Copied to `%LOCALAPPDATA%\vicinae\data\shortcuts\shortcuts.json` |
| `dotfiles/vicinae/.local/share/vicinae/scripts/kill-wsl.ps1` | Windows script command for `wsl --shutdown` | Ignored by Stow | Copied to `%LOCALAPPDATA%\vicinae\data\scripts\kill-wsl.ps1` |

Sync helpers run from WSL in this repository:

- Push dotfiles from this repository to Windows: `make sync-dotfiles-windows`
- Install Windows Vicinae extensions from WSL: `make install-vicinae-extensions-windows` (pass `VICINAE_EXTENSIONS_FLAGS=--update` to refresh installed store extensions), or natively in Windows PowerShell with `python utils\install-vicinae-extensions.py`
- Pull Windows Vicinae settings, shared config, shortcuts, and scripts back into this repository: `make sync-vicinae-windows`
- Apply dotfiles on macOS: `make sync-dotfiles-macos`
- Apply dotfiles on Linux: `make sync-dotfiles-linux`

Neither helper copies `vicinae.db`, clipboard history, or secret extension preferences.

## Launcher triggers by machine

| Machine | Trigger | Configured in |
| --- | --- | --- |
| Windows | Bare Windows key (`super`) | `%LOCALAPPDATA%\vicinae\config\settings.json` |
| macOS (`ecologie`) | `Command+Space` (`cmd+space`) | `~/.config/vicinae/settings.json` |
| Ubuntu devbox (`en`) | `Alt+Space` (`vicinae toggle`), `Super+V` (Clipboard History) | `dotfiles/hyprland/.config/hypr/hyprland.conf` |

## Extensions by machine

`tasks/vicinae-extensions.yml` runs `utils/install-vicinae-extensions.py` to install OS-appropriate extensions on macOS (`local-macos.yml`) and the Ubuntu devbox (`local-devbox.yml`). On Windows, run `make install-vicinae-extensions-windows` from WSL, or run `python utils\install-vicinae-extensions.py` directly in PowerShell.

The installer reads store extensions referenced in `shared.json` and the OS settings file (`settings.macos.json`, `settings.linux.json`, or `settings.win.json`), merges additional OS-specific store extensions and custom git extensions from `conf/vicinae/extensions.json`, and extracts or builds them into Vicinae's local extensions directory.

- Run only extension installation on macOS: `ansible-playbook local-macos.yml --tags vicinae-extensions`
- Run Vicinae and extension installation on the Ubuntu devbox: `ansible-playbook local-devbox.yml --tags vicinae --ask-become-pass`
- Force checking for store extension updates: pass `-e vicinae_extensions_update=true` to Ansible, or `VICINAE_EXTENSIONS_FLAGS=--update` to `make install-vicinae-extensions-windows`

### Shared across all three machines

- Bitwarden: `jomifepe/bitwarden` (uses `bw` CLI) or native Vicinae `bitwarden` (uses `rbw` CLI). `shared.json` sets `serverUrl` to `https://vault.anasalqoyyum.dev/` and `fetchFavicons` to `true`.
- GitHub: `thomaslombart/github` (or native Vicinae `github`). `shared.json` disables `create-branch`, `create-repository`, `my-discussions`, and `search-discussions`.
- Obsidian: `marcjulian/obsidian` (set the local vault path on each machine).
- Spotify Player: `mattisssa/spotify-player`. `shared.json` disables 25 unused playback and volume commands.
- Google Translate: `gebeto/translate`.
- GIF Search: `josephschmitt/gif-search`.
- Raindrop.io: `lardissone/raindrop-io`.
- Screenshots (local OCR): `anasalqoyyum/vicinae-screenshot` (built from `https://github.com/anasalqoyyum/vicinae-screenshot`; compiles the Apple Vision Swift helper on macOS, installs `tesseract-ocr` on Linux, and uses built-in PowerShell WinRT OCR on Windows).

### Windows

- Install `vicinae-x64-setup.exe` from the latest GitHub release and add `%LOCALAPPDATA%\Programs\Vicinae\bin` to `PATH`.
- Disable Raycast launch-at-login in Windows Startup Apps so Vicinae owns the Windows key after reboot.
- Install Windows extensions from the Raycast Store: `benvp/audio-device` (6 commands disabled in `settings.win.json`), `mooxl/coffee`, and `thomas/color-picker`.
- Disable `audio-device:auto-switch-input`, `audio-device:auto-switch-output`, and `coffee:status` if they fail on background intervals.
- Windows virtual desktop hotkeys (`Alt+1..5` and `Alt+Shift+1..5`) are not provided by Vicinae, because Vicinae only uses the public `IVirtualDesktopManager` COM interface. Use a dedicated Windows virtual desktop helper (such as AutoHotkey v2 with `VirtualDesktopAccessor.dll` or `vdesk`) if you want those bindings without Raycast.

### macOS (`ecologie`)

- `tasks/core-brew-setup.yml` installs cask `vicinae` (replacing `raycast`).
- `dotfiles/yabai/.config/yabai/yabairc` sets `yabai -m rule --add app="^Vicinae$" manage=off` so `yabai` does not tile the launcher.
- Quit Raycast or unbind its `Command+Space` shortcut, and disable Raycast launch-at-login.
- Complete Vicinae onboarding on first launch:
  - Grant Accessibility (required for paste, snippets, and window management).
  - Grant Full Disk Access (required for Spotlight file search and Apple Reminders).
  - Grant Notifications (recommended for background extensions).
  - Keep login item enabled.
- Install macOS extensions:
  - `thomaslombart/apple-reminders` (Raycast Store; menu bar command is unsupported)
  - `nhojb/brew` (Raycast Store; menu bar command is unsupported)
  - `benvp/audio-device` (Raycast Store; 6 commands disabled in `settings.macos.json`)
  - `mooxl/coffee` (Raycast Store) or native Vicinae `coffee`
  - `thomas/color-picker` (Raycast Store)
- Use Vicinae's built-in File Search instead of `folder-search`.

### Ubuntu devbox (`en`)

- `tasks/core-setup.yml` installs `pulseaudio-utils` (`pactl`) for Vicinae audio control and the `pulseaudio` extension.
- `tasks/devbox-apps.yml` (`--tags vicinae` or `--tags hyprland`) downloads the SHA-256 verified `Vicinae-x86_64.AppImage`, extracts it to `/usr/local/lib/vicinae`, links `/usr/local/bin/vicinae`, copies desktop files, themes, and icons, grants `cap_dac_override=ep` to `vicinae-input-server`, configures `/etc/modules-load.d/uinput.conf` and `/etc/udev/rules.d/99-uinput.rules`, and adds the user to the `input` group.
- `dotfiles/vicinae/.config/vicinae/settings.linux.json` disables `@tiagem/store.vicinae.coffee:status` by default so its 60-second background poll does not fail on Linux.
- `dotfiles/hyprland/.config/hypr/hyprland.conf` starts `vicinae server`, binds `Alt+Space` to `vicinae toggle`, binds `Super+V` to `vicinae vicinae://launch/clipboard/history`, and defines Hyprland `0.53+` layer rules (`vicinae-blur` and `vicinae-no-animation`).
- Waybar and Hyprland pickers (`notification-history`, `waybar/power-menu`, `waybar/audio-output`, and `waybar/network-toggle`) use `vicinae dmenu` instead of `fuzzel`.
- Install Linux native Vicinae store extensions:
  - Replacements for Windows/macOS extensions: `pulseaudio` (replaces `audio-device`), `coffee`, `color-picker`, and optionally native `bitwarden` (`rbw`).
  - Devbox extras: `hypr`, `hypr-keybinds`, `hyprland-monitors`, `helium`, `mise`, and `zoxide-recent-directories`.
- Log out and back in once after first provisioning so `input` group membership applies to the Hyprland session.
- If mouse clicks on Vicinae popups misbehave on Hyprland, add `"launcher_window": { "layer_shell": { "keyboard_interactivity": "on_demand" } }` to `~/.config/vicinae/settings.json`.

## Manual secrets per machine

Vicinae stores password fields and OAuth tokens in its local SQLite database rather than `settings.json`. Enter these once on each machine in Vicinae Settings:

- Bitwarden credentials (or `rbw` login when using the native Bitwarden extension)
- GitHub personal access token or OAuth login
- Raindrop.io API token
- Spotify Player OAuth login
- Local Obsidian vault path

## Known limitations compared to Raycast

- `MenuBarExtra` commands are unsupported in Vicinae and will not run.
- Raycast extensions that call `launchCommand` or the `@raycast/api` AI namespace fail because those APIs are stubbed out.
- Clipboard history, notes, and calculator history stay local per machine with no built-in cloud sync.
