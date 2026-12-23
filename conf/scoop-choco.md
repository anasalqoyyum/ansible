# Scoop and Chocolatey Installed Packages

## Scoop and Chocolatey

❯ scoop list
Installed apps:

❯ scoop list
Installed apps:

Name              Version    Source    Updated             Info
----              -------    ------    -------             ----
7zip              26.05      main      2026-10-25 19:21:13
btop              1.0.5      main      2026-06-03 23:03:22
fd                10.5.0     main      2026-10-25 19:21:14
ffmpeg            9.0.2      main      2026-10-25 19:21:26
fzf               0.74.5     main      2026-10-25 19:21:27
gh                2.103.2    main      2026-10-25 19:21:29
imagemagick       7.1.2-34   main      2026-10-25 19:21:35
innounp           2.71.2     main      2026-10-25 19:21:35
jq                1.8.2      main      2026-09-05 14:52:34
komorebi          0.1.41     extras    2026-05-10 00:04:57
komorebi-switcher 0.10.2     amrbashir 2026-10-25 19:21:37
lazygit           0.66.2     extras    2026-10-25 19:21:38
mise              2026.10.19 main      2026-10-25 19:21:43
neofetch          7.1.0      main      2023-02-08 23:29:16
neovim            0.12.6     main      2026-10-25 19:21:50
poppler           26.09.0-0  main      2026-10-25 19:21:54
resvg             0.47.0     main      2026-09-05 14:52:41
ripgrep           15.2.0     main      2026-08-03 10:55:31
starship          1.27.0     main      2026-10-25 19:21:55
vcredist2022      14.51.362… extras    2026-08-03 10:55:37
whkd              0.2.10     extras    2026-05-10 00:04:58
wslcompact        8.7        .oki      2025-08-01 16:40:22
yazi              26.9.1     main      2026-09-05 14:52:12
zoxide            0.10.0     main      2026-08-03 10:55:39

scoop install yazi
scoop install ffmpeg 7zip jq poppler fd ripgrep fzf zoxide resvg imagemagick
winget install -e --id ZedIndustries.Zed

❯ choco list -localonly
bitwarden-cli 2026.2.0
Chocolatey v1.3.1
chocolatey 1.3.1
chocolatey-compatibility.extension 1.0.0
chocolatey-core.extension 1.4.0
chocolatey-windowsupdate.extension 1.0.5
gsudo 2.3.0
KB2919355 1.0.20160915
KB2919442 1.0.20160915
KB2999226 1.0.20181019
KB3033929 1.0.5
KB3035131 1.0.3
llvm 21.1.7
lxrunoffline 3.5.0
microsoft-openjdk11 11.0.18
openssl 3.3.1
vcredist140 14.40.33810
vcredist2015 14.0.24215.20170201
wezterm 20240203.110809.0
wezterm.install 20240203.110809.0
wiztree 4.14.0
21 packages installed.

## Manually installed packages on Windows:

- helium
- zen
- rustup
- tailscale
- zed
- herdr
- codex
- claude
- pi
- opencode
- tencent/browserskill

## Work PC

'7zip.7zip','aristocratos.btop4win','sharkdp.fd','Gyan.FFmpeg','junegunn.fzf','GitHub.cli','ImageMagick.ImageMagick','jqlang.jq','JesseDuffield.lazygit','jdx.mise','Neovim.Neovim','oschwartz10612.Poppler','linebender.resvg','
BurntSushi.ripgrep.MSVC','Starship.Starship','sxyazi.yazi','ajeetdsouza.zoxide' | ForEach-Object { winget install --id $_ --exact --source winget --accept-source-agreements --accept-package-agreements }

## BrowserSkill on Windows

On Windows x64, run [Tencent's installer](https://github.com/Tencent/BrowserSkill/blob/main/AGENT_INSTALL.md#1-install-the-cli) in PowerShell, not in WSL. No administrator privileges are needed.

```powershell
irm https://raw.githubusercontent.com/Tencent/BrowserSkill/main/install.ps1 | iex
bsk --version
```

The installer puts `bsk.exe` in `$HOME\.local\bin` and adds it to your user `PATH`. Restart any already-running agent that can't find `bsk`.

Install the extension for [Chrome](https://chromewebstore.google.com/detail/hhcmgoofomhgciiibhipgmgkgnoenaoi) or [Edge](https://microsoftedge.microsoft.com/addons/detail/browserskill/emacgiaaaiojkkpkddmmdfhmokgmnikg), enable the local connection, then run `bsk doctor`. `Connected · Unpaired` is usable; local pairing is optional.

If Pi runs natively on Windows and doesn't already load the repo-managed skill, run `bsk install-skill --harness pi --json` and restart Pi. The Windows install is separate from the Linux `bsk` installed inside WSL by the [Ansible task](../tasks/browser-skill-setup.yml).
