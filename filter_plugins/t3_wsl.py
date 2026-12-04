import re


ASSIGNMENT = re.compile(r"^[ \t]*([^ \t#=\r\n][^=\r\n]*)=", re.MULTILINE)
VALUE_WHITESPACE = re.compile(r"[ \t\r\n]*")
MANAGED_KEYS = {"T3CODE_PORT", "T3CODE_LAN", "T3CODE_HOST"}


def t3_wsl_service_env(contents, port):
    result = [f"T3CODE_PORT={port}\nT3CODE_LAN=true\n"]
    cursor = 0
    while (assignment := ASSIGNMENT.search(contents, cursor)) is not None:
        result.append(contents[cursor:assignment.start()])
        key = assignment[1].strip(" \t").removeprefix("export ").lstrip(" \t")
        value_start = assignment.end()
        # Node's dotenv parser can skip newlines after an initial space or tab.
        if contents.startswith((" ", "\t"), value_start):
            value_start = VALUE_WHITESPACE.match(contents, value_start).end()
        value_end = value_start
        quote = contents[value_start:value_start + 1]
        if quote in ('"', "'", "`"):
            closing = contents.find(quote, value_start + 1)
            if closing != -1:
                value_end = closing + 1
        newline = contents.find("\n", value_end)
        cursor = len(contents) if newline == -1 else newline + 1
        if key not in MANAGED_KEYS:
            result.append(contents[assignment.start():cursor])
    result.append(contents[cursor:])
    return "".join(result)


class FilterModule:
    def filters(self):
        return {"t3_wsl_service_env": t3_wsl_service_env}
