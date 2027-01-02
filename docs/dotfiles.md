# Dotfiles sync

This guide explains the dotfile sync targets, Stow behavior on Linux and macOS, Windows file copying, agent skill management, and T3 Code configuration merging.

For tool-specific configuration details, see [docs/rex.md](rex.md) and [docs/vicinae.md](vicinae.md).

## Make targets

Apply dotfiles from this repository:

- Linux: `make sync-dotfiles-linux`
- macOS: `make sync-dotfiles-macos`
- Windows, from WSL: `make sync-dotfiles-windows`

Pull local or Windows edits back into this repository:

- Local dotfiles on Linux or macOS: `make copy-local`
- Rex shortcuts from Windows, in WSL: `make sync-rex-windows`
- Zed config from Windows, in WSL: `make sync-zed-windows`
- Vicinae config, shortcuts, and scripts from Windows, in WSL: `make sync-vicinae-windows`

Other helpers:

- Install Windows Vicinae extensions: `make install-vicinae-extensions-windows` in WSL, or `python utils\install-vicinae-extensions.py` in PowerShell
- Test sync and migration behavior: `make test-dotfiles`
- Remove `.DS_Store` files: `make clean-dsstore`

## Linux and macOS sync with Stow

Linux and macOS use GNU Stow with `--no-folding`. Directories such as `~/.pi/agent` remain real directories, and only managed files link into `~/.dotfiles`. New auth files, caches, and sessions stay in your home directory outside repo sync.

### Broken symlink cleanup

After `rsync`, Linux and macOS check links in your home directory and under top-level paths supplied or retired by Stow packages. Sync unlinks a broken link only when its target matches `~/.dotfiles/<package>/<same home path>`. It leaves regular files, directories, and unrelated links alone.

Preview the cleanup without changing files:

```bash
ansible-playbook local-linux.yml --check --tags dotfiles -v
```

Use `local-macos.yml` on macOS.

### Legacy Stow directory migration

Before syncing, the playbook moves local-only entries and known runtime state out of any legacy Stow directory links. It preserves file permissions and refuses to overwrite unrelated local files. Check mode previews these moves without modifying files.

On the first migration, entries absent from the repo stay as local state, including previously removed configuration files. Stop applications that write to those directories before running the first sync.

### Local `node_modules`

Local `node_modules` directories under managed code stay in `~/.dotfiles` so imports through symlinked code resolve. `rsync` protects those dependencies from deletion.

## Windows sync

Windows uses file copies instead of Stow. It keeps destination-only files outside managed skill directories, so remove other deleted repo files manually on Windows.

## Agent skills

Sync mirrors each repo skill that has a top-level `SKILL.md`. It overwrites local edits and deletes extra files inside those mirrored skills, subject to the `rsync` exclusions. Local-only skills stay in place.

- Linux and macOS mirror skills into `~/.dotfiles/agents/.agents/skills/`. Run `make copy-local` before syncing to keep local skill updates.
- Windows mirrors separate copies into `.agents/skills`, `.claude/skills`, and `.gemini/config/skills` under the Windows home directory. Save edits made to those copies separately before syncing. Windows skips `synced/` in all three directories.
- On Linux and macOS, Claude links to shared skills individually and stores its cloud skills in `~/.claude/skills/synced/`. If that path still links to `~/.agents/skills/synced/`, sync moves the directory back into Claude's folder. `make copy-local` excludes both paths.

### Pruning retired skills

On all three platforms, sync records complete skill directories that match the repo in `~/.local/state/ansible/dotfile-skills.json` under the destination home directory. Later syncs remove a recorded skill directory only if the repo no longer has it and the installed directory still matches what sync recorded. Local-only skills, locally modified retired skills, and Claude's `synced/` directory stay in place.

The first sync cannot identify retired skills that were already absent from the repo.

Preview skill removals:

- Linux or macOS: `ansible-playbook local-linux.yml --check --tags dotfiles -v` (or `local-macos.yml`)
- Windows, from WSL: `./utils/sync-dotfiles-to-windows.sh --preview-skill-prune`

## T3 Code configuration

T3 Code's `keybindings.json` and custom themes under `dotfiles/t3code/.t3/userdata/themes/` are shared dotfiles. The first sync on Linux or macOS moves an existing `keybindings.json` copy to `~/.local/state/ansible/` before linking the repo file. Sync copies theme files on every platform because T3 Code ignores symlinked themes. It overwrites local edits to repo themes and leaves local-only themes in place. Edit repo themes in the repo, since `make copy-local` does not pick up changes made in `~/.t3`. To retire a theme, delete its file from both the repo and `~/.t3/userdata/themes/`.

`settings.json` holds private and machine-specific values, so sync merges only the keys declared in `conf/t3code/settings.json`. The repo value wins for those keys, so edit `conf/t3code/settings.json` rather than changing them in the T3 UI.

Entries in `favorites` and `disabledAgentMcpServers` are added to the machine's existing values. Removing an entry from the repo does not remove it from machines that already have it.

## Sync exclusions

`dotfiles/.sync-exclude` lists runtime paths excluded from both forward sync and `make copy-local`, including Pi credentials, sessions, and caches. This prevents ignored runtime files in the repo directory from being copied back into your home directory. New runtime files stay outside `~/.dotfiles` and its copy source.
