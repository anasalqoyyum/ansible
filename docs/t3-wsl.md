# T3 Code on a fixed WSL port

The WSL server uses the standalone T3 binary and its official systemd user
service. It does not run through `npx`. T3's installer verifies the release
archive checksum and installs under `~/.t3/runtime/versions/<version>/`, with a
`~/.local/bin/t3` command. Each playbook run checks for the latest nightly using
`T3CODE_CHANNEL=nightly`, then reconciles the service to the installed version.
See the [upstream installation guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/install.md).

## Apply the WSL configuration

Enable systemd in WSL and install/authenticate provider CLIs inside Ubuntu first.
Before migrating an existing desktop-managed backend, stop its active threads,
back up `~/.t3/userdata`, and set **Settings → Sharing & access → WSL backend**
to **Off** in the Windows desktop app. Leave the Windows local environment on.
Two T3 servers must not share the same data directory at the same time.

From this repo in WSL:

```bash
ansible-playbook local-linux.yml --tags t3code \
  -e install_t3_wsl=true --ask-become-pass
```

The task installs/reconciles `t3code.service`, enables user lingering, and sets
these entries in `~/.t3/service.env`:

```dotenv
T3CODE_PORT=3775
T3CODE_LAN=true
```

Ansible removes any `T3CODE_HOST` assignment because it overrides LAN mode.
This also migrates existing loopback-only installations. Other environment
entries remain unchanged. The task restarts the service when these settings
change.

A systemd drop-in adds the user tool PATH so Codex, Claude, and mise-managed Node
remain available. It also sets `DISPLAY=:0`, WSLg's X server, so agents can run
headed browser tests. The official installer owns the generated service unit.
Existing databases, authentication, projects, threads, and the environment ID in
`~/.t3/userdata/environment-id` remain in place. Do not copy that runtime data or
pairing credentials into this repo.

The service starts when Ubuntu WSL starts. This does not add a Windows task to
start the distro at Windows login. Restart after changing the port or PATH:

```bash
systemctl --user restart t3code.service
```

## Connect directly over the LAN

Use WSL 2 mirrored networking. Follow the
[Hyper-V firewall instructions](../PREREQUISITES.md#allow-through-hyper-v-firewall)
to allow inbound TCP port 3775 on Windows.

The playbook enables LAN mode and removes the explicit host override. After
applying it, check that the service listens beyond loopback:

```bash
ss -ltnp 'sport = :3775'
```

From another machine on the LAN, use the Windows host's LAN IP address:

```bash
curl -fsS "http://<windows-lan-ip>:3775/.well-known/t3/environment"
```

Open `http://<windows-lan-ip>:3775/pair` or pair a native client with a fresh
token from `~/.local/bin/t3 pair`. Direct HTTP is unencrypted. Use a trusted LAN
and restrict the firewall rule to that network. For HTTPS, use the Tailscale
route below.

## Expose WSL through Windows Tailscale

LAN mode also accepts loopback connections, so Windows Tailscale Serve can
continue forwarding HTTPS to `127.0.0.1:3775`. Both access paths can coexist.
If you only need tailnet access, leave the inbound Hyper-V rule for port 3775
closed and check that no broader rule allows LAN traffic. Direct LAN HTTP
bypasses Tailscale access controls and TLS.

In Windows PowerShell, first confirm that Ubuntu WSL responds locally and inspect
the existing Serve routes:

```powershell
Invoke-RestMethod http://127.0.0.1:3775/.well-known/t3/environment
tailscale serve status
```

The descriptor must report Linux. Port 8443 must be unused or already point to
`http://127.0.0.1:3775`. Add the WSL route on that port:

```powershell
tailscale serve --bg --https=8443 http://127.0.0.1:3775
```

On Real, Windows T3 uses `https://real.pipefish-sirius.ts.net/` and WSL uses
`https://real.pipefish-sirius.ts.net:8443/`. Windows Tailscale terminates HTTPS for
both servers, using different ports. WSL needs no second Tailscale instance.
See the [Serve reference](https://tailscale.com/docs/reference/tailscale-cli/serve).

## Pair clients and linked environments

Run `~/.local/bin/t3 pair` in WSL and paste its `Token:` value into the desktop's
Add environment dialog with `http://localhost:3775`. Keep the managed WSL backend
off; this desktop connection points to the standalone service instead.

For `en`, create the link in **Linked environments · en**, using the WSL HTTPS
address and a fresh WSL pairing token. Full access allows it to read and control
existing WSL threads. The direct link from `en` to WSL was created on 2026-11-11.
The WSL environment ID is `bf14f5df-725f-435c-8d96-f6b34bff2a48`; its reported
label is still `Real`, derived from the distro's hostname.

## Sign in to Antigravity

The headless service cannot sign in from T3's provider settings. `agy` fails
with `No browser is available here (no graphical display is available to open a
browser)` before it prints a Google link, so T3 has nothing to show. T3 also
uses its own profile under `~/.t3/userdata/providers/antigravity/<hash>/`, so the
`agy` login in `~/.gemini` does not apply.

Sign in once from a terminal on the WSL host itself, not from an SSH client
machine, into T3's profile:

```bash
P=~/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32
GEMINI_HOME=$P AGY_ACP_FORCE_FILE_STORAGE=1 agy acp --login --gemini-dir $P --app-data-dir antigravity-acp
```

Open the printed Google link in any browser, then paste the authorization code
or the full URL of the page you land on. Click Refresh on the Antigravity
provider in T3 afterward.

The profile hash can differ per install; use the directory that exists under
`~/.t3/userdata/providers/antigravity/`.

## Verify

```bash
systemctl --user is-enabled t3code.service
systemctl --user is-active t3code.service
ss -ltnp 'sport = :3775'
curl -fsS http://127.0.0.1:3775/.well-known/t3/environment
```

From a tailnet machine, check the HTTPS route:

```bash
curl -fsS https://real.pipefish-sirius.ts.net:8443/.well-known/t3/environment
```

The local and HTTPS descriptors must identify the same Linux environment. The
fixed-port migration was verified with a service restart, the original Scratch
thread, and Codex, Claude, and Node version checks. Its initial binary came from
the Windows desktop's WSL runtime; the Ansible task uses the upstream standalone
installer for a repeatable setup.
