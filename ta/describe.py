import os
import shlex

GATED_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}

_DANGEROUS_CMDS = {"rm", "rmdir", "mv", "dd", "chmod", "chown", "kill",
                   "shutdown", "reboot", "curl", "wget", "scp", "rsync"}
_REDIRECTS = (">", ">>")
_DANGEROUS_GIT = {"push", "reset", "clean", "rebase"}
_INSTALLERS = {"npm", "pnpm", "yarn", "pip", "pip3", "brew", "cargo",
               "gem", "apt", "apt-get"}
_INSTALL_VERBS = {"install", "add", "uninstall", "remove", "publish"}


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
    if any(s in command for s in _REDIRECTS):
        return "dangerous"
    try:
        tokens = shlex.split(command)
    except ValueError:
        return "dangerous"
    for head, rest in _command_heads(tokens):
        base = os.path.basename(head)
        if base in _DANGEROUS_CMDS:
            return "dangerous"
        if base == "git" and rest and rest[0] in _DANGEROUS_GIT:
            return "dangerous"
        if base in _INSTALLERS and any(v in rest for v in _INSTALL_VERBS):
            return "dangerous"
    return "safe"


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
    for head, rest in _command_heads(tokens):
        base = os.path.basename(head)
        if base in ("rm", "rmdir"):
            return ("delete", "🗑", "Удалить файлы/папку")
        if base == "git" and rest:
            if rest[0] == "push":
                return ("git_push", "⬆️", "Отправить коммиты в удалённый репозиторий")
            if rest[0] in ("reset", "clean", "rebase"):
                return ("git_danger", "⚠️", f"git {rest[0]}")
        if base in _INSTALLERS:
            return ("install", "📦", "Установить/изменить пакеты")
        if base in ("curl", "wget", "scp", "rsync"):
            return ("network", "🌐", "Сетевой запрос наружу")
        if base == "mv":
            return ("move", "📂", "Переместить/переименовать файлы")
        if base in ("chmod", "chown"):
            return ("perms", "🔑", "Изменить права доступа")
    if any(s in command for s in _REDIRECTS):
        return ("write", "✏️", "Записать в файл")
    return ("bash", "⚙️", "Выполнить команду")


def _describe_bash(command, detail_level, proj):
    cat, emoji, label = _bash_category(command)
    if detail_level == "full":
        text = f"{emoji} {label}: `{command}`"
    elif detail_level == "medium":
        try:
            head = shlex.split(command)[0]
        except (ValueError, IndexError):
            head = "?"
        text = f"{emoji} {label} (`{os.path.basename(head)}`)"
    else:
        text = f"{emoji} {label} (проект {proj})"
    return {"emoji": emoji, "category": cat, "text": text, "dangerous": True}


def _describe_file_edit(path, detail_level, proj):
    base = os.path.basename(path) if path else "файл"
    if detail_level == "full":
        text = f"✏️ Изменить файл: {path or base}"
    elif detail_level == "medium":
        text = f"✏️ Изменить файл `{base}`"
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
