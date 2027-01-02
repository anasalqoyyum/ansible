local function bind_input(key, text)
    rex.bind(key, function(ctx)
        rex.call("com.superlogical.terminal.input", {
            session_id = ctx.session_id,
            block_id = ctx.block_id,
            args = { parts = { { text = text } } },
        })
        return true
    end)
end

bind_input("ctrl+.", "\027[46;5u")
bind_input("ctrl+enter", "\027[13;5u")
bind_input("shift+enter", "\027[13;2u")
bind_input("alt+enter", "\027[13;3u")

rex.bind("ctrl+shift+f", "client.find.open")
rex.bind("ctrl+v", "pane.paste")
rex.bind("ctrl+c", "pane.copy")

rex.bind("ctrl+a>ctrl+a", "pane.send_key", { key = "ctrl+a" })
for index = 1, 9 do
    rex.bind("ctrl+a>" .. index, "client.tab.goto", { index = index })
end

rex.bind("ctrl+a>shift+h", "client.tab.previous")
rex.bind("ctrl+a>shift+left", "client.tab.previous")
rex.bind("ctrl+a>shift+l", "client.tab.next")
rex.bind("ctrl+a>shift+right", "client.tab.next")

rex.bind("ctrl+a>n", "session.new")
rex.bind("ctrl+a>f", "session.switch")
rex.bind("ctrl+a>shift+k", "session.previous")
rex.bind("ctrl+a>shift+up", "session.previous")
rex.bind("ctrl+a>shift+j", "session.next")
rex.bind("ctrl+a>shift+down", "session.next")

rex.bind("ctrl+a>v", "pane.split.right")
rex.bind("ctrl+a>b", "pane.split.down")
rex.bind("ctrl+a>shift+b", "client.sidebar.toggle")
rex.bind("ctrl+alt+b", "client.sidebar.toggle")
rex.bind("ctrl+a>r", "client.config.reload")
rex.bind("ctrl+a>shift+r", "client.mode.enter", { name = "resize" })

for key, direction in pairs({ h = "left", j = "down", k = "up", l = "right" }) do
    rex.bind("ctrl+a>" .. key, "pane.focus", { direction = direction })
    rex.bind("resize/" .. key, "pane.resize", { direction = direction })
    rex.bind("resize/" .. direction, "pane.resize", { direction = direction })
end

if package.config:sub(1, 1) == "\\" then
    local function bind_shell_tab(key, name, title, command)
        rex.action{
            name = name,
            title = title,
            run = function()
                return rex.session.new_window{
                    layout = rex.layout.block{
                        flavor = "com.superlogical.terminal.shell",
                        options = { shell = "none", command = command },
                    },
                }
            end,
        }
        rex.bind(key, name)
    end

    bind_shell_tab("ctrl+shift+1", "new_wsl_tab", "New Tab: WSL", { "wsl.exe", "--cd", "~" })
    rex.bind("ctrl+a>c", "new_wsl_tab")
    bind_shell_tab("ctrl+shift+2", "new_pwsh_tab", "New Tab: PowerShell 7", { "pwsh.exe", "-NoLogo" })
else
    rex.bind("ctrl+a>c", "client.tab.new")
end
