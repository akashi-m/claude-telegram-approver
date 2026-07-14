import os
import re
import shlex

GATED_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

_REDIRECTS = (">", ">>")
_INSTALLERS = {"npm", "pnpm", "yarn", "pip", "pip3", "brew", "cargo",
               "gem", "apt", "apt-get"}

# ---- fail-safe allowlist classification ------------------------------------
# Default to "dangerous"; return "safe" ONLY for a single, simple, known
# read-only command. Over-gating (asking too often) is acceptable by design;
# under-gating (a dangerous command slipping through as "safe") is not.
_SHELL_META = [";", "|", "&", "<", ">", "`", "$(", "(", ")", "\n", "\r"]
_WRAPPER_HEADS = {"sudo", "doas", "env", "xargs", "nice", "time", "nohup",
                  "command", "watch", "timeout"}
_SAFE_HEADS = {"ls", "pwd", "echo", "cat", "head", "tail", "wc", "grep", "egrep",
               "fgrep", "rg", "which", "type", "file", "stat", "du", "df", "tree",
               "date", "whoami", "hostname", "uname", "cut", "sort", "uniq", "tr",
               "column", "jq", "diff", "cmp", "printenv", "id", "basename",
               "dirname", "realpath", "readlink"}
_SAFE_GIT = {"status", "log", "diff", "show", "branch", "remote", "tag",
             "describe", "rev-parse", "ls-files", "blame", "config", "stash",
             "shortlog", "reflog", "cat-file"}
_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def project_name(cwd):
    if not cwd:
        return "проект"
    return os.path.basename(os.path.normpath(cwd)) or "проект"


def _command_heads(tokens):
    seps = {";", "&&", "||", "|", "&"}
    heads, current = [], []
    for t in tokens:
        if t in seps:
            if current:
                heads.append((current[0], current[1:]))
                current = []
        else:
            current.append(t)
    if current:
        heads.append((current[0], current[1:]))
    return heads


def classify_bash(command: str) -> str:
    if not command.strip():
        return "safe"
    if any(m in command for m in _SHELL_META):   # any shell metachar → gate
        return "dangerous"
    try:
        tokens = shlex.split(command)
    except ValueError:
        return "dangerous"
    i = 0
    while i < len(tokens) and _ASSIGN.match(tokens[i]):  # skip VAR=val prefixes
        i += 1
    if i >= len(tokens):
        return "safe"                              # only env assignments, no exec
    head = os.path.basename(tokens[i])
    rest = tokens[i + 1:]
    if head in _WRAPPER_HEADS:
        return "dangerous"                         # can't vouch for the wrapped cmd
    if head == "git":
        sub = rest[0] if rest else ""
        if sub in _SAFE_GIT:
            if sub in ("branch", "tag") and any(a in ("-d", "-D", "--delete", "-m", "-M") for a in rest[1:]):
                return "dangerous"
            return "safe"
        return "dangerous"
    if head in _SAFE_HEADS:
        if head == "find" and any(a in ("-delete", "-exec", "-execdir", "-ok", "-okdir") for a in rest):
            return "dangerous"
        return "safe"
    return "dangerous"


def is_gated(tool_name: str, tool_input: dict) -> bool:
    if tool_name in GATED_TOOLS:
        return True
    if tool_name == "Bash":
        return classify_bash(tool_input.get("command", "")) == "dangerous"
    return False


def _bash_category(command):
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()
    heads = _command_heads(tokens)
    first_head = os.path.basename(heads[0][0]) if heads else "?"
    for head, rest in heads:
        base = os.path.basename(head)
        if base in ("rm", "rmdir"):
            return ("delete", "🗑", "Удалить файлы/папку", base)
        if base == "git" and rest:
            if rest[0] == "push":
                return ("git_push", "⬆️", "Отправить коммиты в удалённый репозиторий", base)
            if rest[0] in ("reset", "clean", "rebase"):
                return ("git_danger", "⚠️", f"git {rest[0]}", base)
        if base in _INSTALLERS:
            return ("install", "📦", "Установить/изменить пакеты", base)
        if base in ("curl", "wget", "scp", "rsync"):
            return ("network", "🌐", "Сетевой запрос наружу", base)
        if base == "mv":
            return ("move", "📂", "Переместить/переименовать файлы", base)
        if base in ("chmod", "chown"):
            return ("perms", "🔑", "Изменить права доступа", base)
    if any(s in command for s in _REDIRECTS):
        return ("write", "✏️", "Записать в файл", first_head)
    return ("bash", "⚙️", "Выполнить команду", first_head)


def _describe_bash(command, detail_level, proj):
    cat, emoji, label, head = _bash_category(command)
    dangerous = classify_bash(command) == "dangerous"
    if detail_level == "full":
        text = f"{emoji} {label}: {command}"
    elif detail_level == "medium":
        text = f"{emoji} {label} ({head})"
    else:
        text = f"{emoji} {label} (проект {proj})"
    return {"emoji": emoji, "category": cat, "text": text, "dangerous": dangerous}


def _describe_file_edit(path, detail_level, proj):
    base = os.path.basename(path) if path else "файл"
    if detail_level == "full":
        text = f"✏️ Изменить файл: {path or base}"
    elif detail_level == "medium":
        text = f"✏️ Изменить файл {base}"
    else:
        text = f"✏️ Изменить файл (проект {proj})"
    return {"emoji": "✏️", "category": "file_edit", "text": text, "dangerous": False}


def describe_action(tool_name, tool_input, detail_level, cwd=None):
    proj = project_name(cwd)
    if tool_name == "Bash":
        return _describe_bash(tool_input.get("command", ""), detail_level, proj)
    if tool_name in ("Write", "Edit", "MultiEdit"):
        return _describe_file_edit(tool_input.get("file_path", ""), detail_level, proj)
    if tool_name == "NotebookEdit":
        return _describe_file_edit(tool_input.get("notebook_path", ""), detail_level, proj)
    return {"emoji": "⚙️", "category": tool_name,
            "text": f"⚙️ Действие: {tool_name} (проект {proj})", "dangerous": False}
