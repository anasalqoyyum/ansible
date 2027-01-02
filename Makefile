HOME_DIR := $(HOME)
DOTFILES_SRC := ./dotfiles/
DOTFILES_DEST := $(HOME_DIR)/.dotfiles/
DOTFILES_EXCLUDES := ./dotfiles/.sync-exclude
DETECTED_WINDOWS_USER := $(shell if command -v cmd.exe >/dev/null 2>&1; then cmd.exe /c 'echo %USERNAME%' 2>/dev/null | tr -d '\r' | tail -n 1; fi)
WINDOWS_USER := $(or $(WINDOWS_USER),$(DETECTED_WINDOWS_USER))
WINDOWS_HOME := /mnt/c/Users/$(WINDOWS_USER)
REX_WINDOWS_DIR ?= $(WINDOWS_HOME)/AppData/Roaming/rex
REX_DOTFILES_DIR := ./dotfiles/rex/.config/rex
ZED_WINDOWS_DIR ?= $(WINDOWS_HOME)/AppData/Roaming/Zed
ZED_DOTFILES_DIR := ./dotfiles/zed/.config/zed
VICINAE_WINDOWS_DIR ?= $(WINDOWS_HOME)/AppData/Local/vicinae
VICINAE_DOTFILES_DIR := ./dotfiles/vicinae

.PHONY: setup-devbox test-linux-setup test-devbox test-tool-upgrades check-devbox validate-devbox ssh-devbox-vault test-dotfiles test-vicinae-extensions copy-local sync-dotfiles-linux sync-dotfiles-macos sync-dotfiles-windows sync-rex-windows enable-rex-tailscale-windows sync-zed-windows sync-vicinae-windows install-vicinae-extensions-windows clean-dsstore bootstrap-collections syntax-check lint check-linux check-macos validate validate-linux validate-macos ssh-linux-vault ssh-macos-vault ssh-linux-vault-file ssh-macos-vault-file

VAULT_PASSWORD_FILE ?= .vault_pass

copy-local:
	rsync -a \
		--exclude-from="$(DOTFILES_EXCLUDES)" \
		"$(DOTFILES_DEST)" "$(DOTFILES_SRC)"
	if [ -d "$(DOTFILES_DEST)agents/.agents/skills" ]; then \
		mkdir -p "$(DOTFILES_SRC)agents/.agents/skills" && \
		rsync -a --delete \
			--exclude=/synced/ \
			--exclude-from="$(DOTFILES_EXCLUDES)" \
			"$(DOTFILES_DEST)agents/.agents/skills/" "$(DOTFILES_SRC)agents/.agents/skills/"; \
	fi

setup-devbox:
	bash run-devbox.sh

test-linux-setup:
	uv run --no-project --with pyyaml --with ansible-core python -B -m unittest discover -s tests -p 'test_linux_setup.py' -v

test-devbox:
	uv run --no-project --with pyyaml --with ansible-core python -B -m unittest discover -s tests -p 'test_devbox.py' -v

test-tool-upgrades:
	uv run --no-project --with pyyaml --with ansible-core python -B -m unittest discover -s tests -p 'test_tool_upgrades.py' -v

test-dotfiles:
	uv run --no-project --with pyyaml python -B -m unittest discover -s tests -p 'test_dotfiles.py' -v

test-vicinae-extensions:
	uv run --no-project --with pyyaml python -B -m unittest discover -s tests -p 'test_vicinae_extensions.py' -v

bootstrap-collections:
	ansible-galaxy collection install -r requirements.yml

syntax-check:
	ansible-playbook local-linux.yml --syntax-check
	ansible-playbook local-macos.yml --syntax-check
	ansible-playbook local-devbox.yml --syntax-check

lint:
	uvx --from ansible-lint ansible-lint local-linux.yml local-macos.yml local-devbox.yml tasks/*.yml

check-linux:
	ansible-playbook local-linux.yml --check --diff --skip-tags "ssh"

check-macos:
	ansible-playbook local-macos.yml --check --diff --skip-tags "ssh"

check-devbox:
	. ./utils/use-classic-sudo.sh; \
	ansible-playbook local-devbox.yml --check --diff --skip-tags "ssh" --ask-become-pass

validate-devbox: validate test-dotfiles test-vicinae-extensions test-devbox test-tool-upgrades check-devbox

ssh-devbox-vault:
	ansible-playbook local-devbox.yml --tags "ssh" --ask-vault-pass

validate: bootstrap-collections syntax-check lint

validate-linux: validate test-linux-setup check-linux

validate-macos: validate test-vicinae-extensions check-macos

ssh-linux-vault:
	ansible-playbook local-linux.yml --tags "ssh" --ask-vault-pass

ssh-macos-vault:
	ansible-playbook local-macos.yml --tags "ssh" --ask-vault-pass

ssh-linux-vault-file:
	ansible-playbook local-linux.yml --tags "ssh" --vault-password-file "$(VAULT_PASSWORD_FILE)"

ssh-macos-vault-file:
	ansible-playbook local-macos.yml --tags "ssh" --vault-password-file "$(VAULT_PASSWORD_FILE)"

sync-dotfiles-linux:
	@. ./utils/use-classic-sudo.sh; \
	ansible-playbook local-linux.yml --tags "dotfiles" --ask-become-pass

sync-dotfiles-macos:
	ansible-playbook local-macos.yml --tags "dotfiles" --skip-tags "linux-only" --ask-become-pass

sync-dotfiles-windows:
	./utils/sync-dotfiles-to-windows.sh

sync-rex-windows:
	@if [ -z "$(WINDOWS_USER)" ]; then \
		echo "Could not detect the Windows user. Set WINDOWS_USER, for example:" >&2; \
		echo "  WINDOWS_USER=doubl make sync-rex-windows" >&2; \
		exit 1; \
	fi
	mkdir -p "$(REX_DOTFILES_DIR)"
	install -C -m 0644 "$(REX_WINDOWS_DIR)/init.lua" "$(REX_DOTFILES_DIR)/init.lua"

enable-rex-tailscale-windows:
	@client="$${REX_CLIENT:-$$(cmd.exe /c 'echo %COMPUTERNAME%' | tr -d '\r' | tail -n 1)}"; \
	test -n "$$client" || { echo "Set REX_CLIENT to the label from rex.exe client ls" >&2; exit 1; }; \
	rex.exe -C "$$client" do client.setting.server.tailscale_owner_only value=true && \
	rex.exe -C "$$client" do client.setting.server.tailscale_enabled value=true

sync-zed-windows:
	@if [ -z "$(WINDOWS_USER)" ]; then \
		echo "Could not detect the Windows user. Set WINDOWS_USER, for example:" >&2; \
		echo "  WINDOWS_USER=doubl make sync-zed-windows" >&2; \
		exit 1; \
	fi
	@if [ ! -d "$(WINDOWS_HOME)" ]; then \
		echo "Windows home directory does not exist: $(WINDOWS_HOME)" >&2; \
		echo "Set WINDOWS_USER if detection picked the wrong account." >&2; \
		exit 1; \
	fi
	mkdir -p "$(ZED_DOTFILES_DIR)"
	install -m 0644 "$(ZED_WINDOWS_DIR)/keymap.json" "$(ZED_DOTFILES_DIR)/keymap.json"
	install -m 0644 "$(ZED_WINDOWS_DIR)/settings.json" "$(ZED_DOTFILES_DIR)/settings.json"

sync-vicinae-windows:
	@if [ -z "$(WINDOWS_USER)" ]; then \
		echo "Could not detect the Windows user. Set WINDOWS_USER, for example:" >&2; \
		echo "  WINDOWS_USER=doubl make sync-vicinae-windows" >&2; \
		exit 1; \
	fi
	@if [ ! -d "$(WINDOWS_HOME)" ]; then \
		echo "Windows home directory does not exist: $(WINDOWS_HOME)" >&2; \
		echo "Set WINDOWS_USER if detection picked the wrong account." >&2; \
		exit 1; \
	fi
	mkdir -p "$(VICINAE_DOTFILES_DIR)/.config/vicinae" "$(VICINAE_DOTFILES_DIR)/.local/share/vicinae/shortcuts" "$(VICINAE_DOTFILES_DIR)/.local/share/vicinae/scripts"
	install -m 0644 "$(VICINAE_WINDOWS_DIR)/config/shared.json" "$(VICINAE_DOTFILES_DIR)/.config/vicinae/shared.json"
	install -m 0644 "$(VICINAE_WINDOWS_DIR)/config/settings.json" "$(VICINAE_DOTFILES_DIR)/.config/vicinae/settings.win.json"
	if [ -f "$(VICINAE_WINDOWS_DIR)/data/shortcuts/shortcuts.json" ]; then \
		install -m 0644 "$(VICINAE_WINDOWS_DIR)/data/shortcuts/shortcuts.json" "$(VICINAE_DOTFILES_DIR)/.local/share/vicinae/shortcuts/shortcuts.json"; \
	fi
	if [ -d "$(VICINAE_WINDOWS_DIR)/data/scripts" ]; then \
		rsync -a --no-specials "$(VICINAE_WINDOWS_DIR)/data/scripts/" "$(VICINAE_DOTFILES_DIR)/.local/share/vicinae/scripts/"; \
	fi

install-vicinae-extensions-windows:
	@if [ -z "$(WINDOWS_USER)" ]; then \
		echo "Could not detect the Windows user. Set WINDOWS_USER, for example:" >&2; \
		echo "  WINDOWS_USER=doubl make install-vicinae-extensions-windows" >&2; \
		exit 1; \
	fi
	@if [ ! -d "$(WINDOWS_HOME)" ]; then \
		echo "Windows home directory does not exist: $(WINDOWS_HOME)" >&2; \
		echo "Set WINDOWS_USER if detection picked the wrong account." >&2; \
		exit 1; \
	fi
	PATH="$(HOME_DIR)/.local/share/mise/shims:$(HOME_DIR)/.local/bin:$$PATH" \
		python3 ./utils/install-vicinae-extensions.py \
		--platform windows \
		--extensions-dir "$(VICINAE_WINDOWS_DIR)/data/extensions" \
		$(VICINAE_EXTENSIONS_FLAGS)

# Target: remove all .DS_Store files recursively
clean-dsstore:
	find . -name ".DS_Store" -type f -delete
	@echo "Cleaned up all .DS_Store files."
