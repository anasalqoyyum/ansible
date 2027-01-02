#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_source="$repo_root/dotfiles/agents/.agents/skills"
synced_pattern='[Ss][Yy][Nn][Cc][Ee][Dd]'

windows_user="${WINDOWS_USER:-}"
if [[ -z "$windows_user" ]]; then
  if command -v cmd.exe >/dev/null 2>&1; then
    windows_user="$(cmd.exe /c 'echo %USERNAME%' 2>/dev/null | tr -d '\r' | tail -n 1)"
  fi
fi

if [[ -z "$windows_user" ]]; then
  echo "Could not detect the Windows user. Set WINDOWS_USER, for example:" >&2
  echo "  WINDOWS_USER=doubl $0" >&2
  exit 1
fi

case "$windows_user" in
. | .. | */* | *\\*)
  echo "Invalid Windows user: $windows_user" >&2
  exit 1
  ;;
esac

windows_home="/mnt/c/Users/$windows_user"
if [[ ! -d "$windows_home" || -L "$windows_home" ]]; then
  echo "Expected a real Windows home directory: $windows_home" >&2
  echo "Set WINDOWS_USER if detection picked the wrong account." >&2
  exit 1
fi

sync_skills() {
  local skill target
  local -a managed=()
  for skill in "$skill_source"/*; do
    [[ -f "$skill/SKILL.md" && ! -L "$skill" ]] || continue
    [[ "${skill##*/}" != $synced_pattern ]] || continue
    managed+=("$skill")
  done

  # Without trailing slashes, --delete applies only inside the named skills.
  if ((${#managed[@]})); then
    for target in "$windows_home"/{.agents,.claude,.gemini/config}/skills; do
      [[ -d "$target" ]] || continue
      if [[ "$(cd "$target" && pwd -P)" != "$target" ]]; then
        echo "Refusing to mirror skills through a symlink: $target" >&2
        exit 1
      fi
      echo "Mirroring skills in $target"
      rsync -aL --checksum --delete --itemize-changes --no-specials \
        --filter=':- .gitignore' "$@" "${managed[@]}" "$target/"
    done
  fi

  python3 "$repo_root/utils/prune-dotfile-skills.py" \
    --source "$skill_source" --home "$windows_home" --windows "$@"
}

if [[ $# -ne 0 ]]; then
  if [[ $# -eq 1 && "$1" == "--preview-skill-prune" ]]; then
    sync_skills --dry-run
    exit
  fi
  echo "Usage: $0 [--preview-skill-prune]" >&2
  exit 2
fi

if [[ ! -d "$skill_source" ]]; then
  echo "Missing repo skills directory: $skill_source" >&2
  exit 1
fi

validate_windows_target() {
  local name="$1"
  local target="$2"
  local expected_prefix="$windows_home/"

  case "$target" in
  "$expected_prefix"*) ;;
  *)
    echo "Refusing to sync $name to unexpected target: $target" >&2
    echo "Expected target to be under: $windows_home" >&2
    exit 1
    ;;
  esac
}

sync_dir() {
  local name="$1"
  local source="$2"
  local target="$3"
  shift 3

  if [[ ! -d "$source" ]]; then
    echo "Missing source for $name: $source" >&2
    exit 1
  fi

  validate_windows_target "$name" "$target"

  mkdir -p "$target"
  echo "Syncing $name: $source -> $target"
  rsync -aL --no-specials --filter=':- .gitignore' "$@" "$source/" "$target/"
}

sync_file() {
  local name="$1"
  local source="$2"
  local target="$3"

  if [[ ! -f "$source" ]]; then
    echo "Missing source for $name: $source" >&2
    exit 1
  fi

  validate_windows_target "$name" "$target"

  mkdir -p "$(dirname "$target")"
  echo "Syncing $name: $source -> $target"
  install -m 0644 "$source" "$target"
}

# The apps rewrite these files at runtime, so only seed a missing copy.
seed_file() {
  local name="$1"
  local target="$3"

  if [[ -e "$target" ]]; then
    echo "Skipping $name: $target already exists"
    return
  fi

  sync_file "$@"
}

sync_dir "agents" "$repo_root/dotfiles/agents/.agents" "$windows_home/.agents" "--exclude=/skills/$synced_pattern"
sync_file "codex agents" "$repo_root/dotfiles/agents/.agents/AGENTS.md" "$windows_home/.codex/AGENTS.md"
seed_file "codex config" "$repo_root/dotfiles/codex/.codex/config.toml" "$windows_home/.codex/config.toml"
sync_file "claude agents" "$repo_root/dotfiles/agents/.agents/AGENTS.md" "$windows_home/.claude/CLAUDE.md"
sync_dir "claude skills" "$skill_source" "$windows_home/.claude/skills" "--exclude=/$synced_pattern"
seed_file "claude settings" "$repo_root/dotfiles/claude/.claude/settings.json" "$windows_home/.claude/settings.json"
sync_file "antigravity agents" "$repo_root/dotfiles/agents/.agents/AGENTS.md" "$windows_home/.gemini/GEMINI.md"
sync_file "antigravity settings" "$repo_root/dotfiles/antigravity/.gemini/antigravity-cli/settings.json" "$windows_home/.gemini/antigravity-cli/settings.json"
sync_dir "antigravity skills" "$skill_source" "$windows_home/.gemini/config/skills" "--exclude=/$synced_pattern"
sync_file "antigravity mcp" "$repo_root/dotfiles/antigravity/.gemini/config/mcp_config.json" "$windows_home/.gemini/config/mcp_config.json"
sync_file "t3code keybindings" "$repo_root/dotfiles/t3code/.t3/userdata/keybindings.json" "$windows_home/.t3/userdata/keybindings.json"
sync_dir "t3code themes" "$repo_root/dotfiles/t3code/.t3/userdata/themes" "$windows_home/.t3/userdata/themes"
echo "Merging t3code settings: $windows_home/.t3/userdata/settings.json"
python3 "$repo_root/utils/merge-t3-settings.py" \
  --shared "$repo_root/conf/t3code/settings.json" \
  --target "$windows_home/.t3/userdata/settings.json"
sync_dir "mise" "$repo_root/dotfiles/mise/.config/mise" "$windows_home/.config/mise"
sync_dir "nvim" "$repo_root/dotfiles/nvim/.config/nvim" "$windows_home/AppData/Local/nvim"
sync_dir "herdr" "$repo_root/dotfiles/herdr/.config/herdr" "$windows_home/.config/herdr"
sync_dir "rex" "$repo_root/dotfiles/rex/.config/rex" "$windows_home/AppData/Roaming/rex"
sync_dir "ghostty themes" "$repo_root/dotfiles/ghostty/.config/ghostty/themes" "$windows_home/.config/ghostty/themes"
sync_dir "pi" "$repo_root/dotfiles/pi/.pi" "$windows_home/.pi"
sync_dir "opencode" "$repo_root/dotfiles/opencode/.config/opencode" "$windows_home/.config/opencode"
sync_file "starship" "$repo_root/dotfiles/starship/.config/starship.toml" "$windows_home/.config/starship/starship.toml"
sync_dir "zed" "$repo_root/dotfiles/zed/.config/zed" "$windows_home/AppData/Roaming/Zed"
sync_file "vicinae shared" "$repo_root/dotfiles/vicinae/.config/vicinae/shared.json" "$windows_home/AppData/Local/vicinae/config/shared.json"
sync_file "vicinae settings" "$repo_root/dotfiles/vicinae/.config/vicinae/settings.win.json" "$windows_home/AppData/Local/vicinae/config/settings.json"
sync_file "vicinae shortcuts" "$repo_root/dotfiles/vicinae/.local/share/vicinae/shortcuts/shortcuts.json" "$windows_home/AppData/Local/vicinae/data/shortcuts/shortcuts.json"
sync_dir "vicinae scripts" "$repo_root/dotfiles/vicinae/.local/share/vicinae/scripts" "$windows_home/AppData/Local/vicinae/data/scripts"
sync_file "whkdrc" "$repo_root/dotfiles/komorebi/.config/komorebi/whkdrc" "$windows_home/.config/komorebi/whkdrc"
sync_file "komorebi" "$repo_root/dotfiles/komorebi/.config/komorebi/komorebi.json" "$windows_home/.config/komorebi/komorebi.json"
sync_file "komorebi applications" "$repo_root/dotfiles/komorebi/.config/komorebi/applications.win.json" "$windows_home/.config/komorebi/applications.json"
sync_file "komorebi bar" "$repo_root/dotfiles/komorebi/.config/komorebi/komorebi.bar.win.json" "$windows_home/.config/komorebi/komorebi.bar.json"

sync_skills
echo "Done."
