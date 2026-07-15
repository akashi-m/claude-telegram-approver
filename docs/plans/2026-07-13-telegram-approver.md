# Telegram Approver — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Дать возможность удалённо аппрувить/выбирать/продолжать сессии Claude Code через Telegram-бота, когда пользователь отошёл от компьютера.

**Architecture:** Постоянный демон на stdlib держит один канал к Telegram и общается с тонкими хук-шимами через файловый спул (`requests/` → `responses/`, `inbox/`). Вся логика хуков вынесена в импортируемый пакет `ta` (тестируемо); хуки в `hooks/` — 4-строчные шимы. Скилл включается/выключается флагом-режимом (`off`/`on`/`auto`).

**Tech Stack:** Python 3.11 (только stdlib: `urllib`, `subprocess`, `secrets`, `json`), тесты — stdlib `unittest`, git для коммитов. macOS (детект простоя через `ioreg`).

**Ссылка на спеку:** `~/.claude/telegram-approver/specs/2026-07-13-telegram-approver-design.md`

---

## Общие соглашения (используются во всех задачах)

- **REPO:** `/Users/iman/.claude/skills/telegram-approver`
- **Запуск теста:** `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_<name> -v`
- **Коммит:** `git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "<msg>"`
- **Рантайм-данные** (config.json с токеном, mode, спул) живут в `~/.claude/telegram-approver/` — **вне** REPO, поэтому в git не попадают. Тесты изолируются через переменную окружения `TA_RUNTIME_DIR`, указывающую на временную папку.

### Итоговая раскладка файлов

```
telegram-approver/            (git root = REPO)
  ta/__init__.py
  ta/paths.py         пути рантайма (env TA_RUNTIME_DIR для тестов)
  ta/config.py        загрузка/сохранение config.json + дефолты
  ta/modes.py         чтение/запись флага-режима off|on|auto
  ta/describe.py      классификатор действий + уровни детализации
  ta/idle.py          простой системы (macOS ioreg)
  ta/ipc.py           спул requests/responses/inbox
  ta/telegram.py      обёртка Bot API на urllib
  ta/hookcommon.py    вся логика хуков (тестируемо)
  ta/install.py       merge/unmerge наших хуков в settings.json
  daemon.py           демон: цикл, роутинг, pid-lock, --self-test
  manage.py           CLI: setup | mode | detail | status | stop | uninstall
  hooks/pretooluse.py шим
  hooks/notification.py шим
  hooks/stop.py       шим
  hooks/session.py    шим (SessionStart и SessionEnd)
  SKILL.md            скилл (frontmatter + инструкция для Claude)
  tests/__init__.py
  tests/test_*.py
```

---

# Milestone A — Фундамент (пакет `ta`, всё юнит-тестируемо)

## Task 1: Инициализация репозитория и пакета

**Files:**
- Create: `REPO/.gitignore`, `REPO/ta/__init__.py`, `REPO/tests/__init__.py`, `REPO/README.md`

- [ ] **Step 1: Создать структуру и git-репо**

```bash
mkdir -p /Users/iman/.claude/skills/telegram-approver/ta /Users/iman/.claude/skills/telegram-approver/tests /Users/iman/.claude/skills/telegram-approver/hooks
cd /Users/iman/.claude/skills/telegram-approver && git init
```

- [ ] **Step 2: Записать файлы-заглушки**

`.gitignore`:
```
__pycache__/
*.pyc
*.tmp
.DS_Store
```

`ta/__init__.py`: (пустой файл)

`tests/__init__.py`: (пустой файл)

`README.md`:
```markdown
# Telegram Approver

Удалённый аппрув/контроль сессий Claude Code через Telegram.
Дом: `~/.claude/skills/telegram-approver`. Рантайм-данные: `~/.claude/telegram-approver/`.
Установка/управление: `python3 manage.py setup|mode|status|stop`.
```

- [ ] **Step 3: Первый коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "chore: scaffold telegram-approver repo"
```

---

## Task 2: `ta/paths.py` — пути рантайма

**Files:**
- Create: `REPO/ta/paths.py`
- Test: `REPO/tests/test_paths.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_paths.py`:
```python
import os
import unittest


class TestPaths(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = "/tmp/ta-test-paths"

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_config_path_under_override(self):
        from ta import paths
        self.assertEqual(str(paths.config_path()), "/tmp/ta-test-paths/config.json")
        self.assertEqual(str(paths.requests_dir()), "/tmp/ta-test-paths/requests")

    def test_ensure_dirs_creates_subdirs(self):
        from ta import paths
        paths.ensure_dirs()
        self.assertTrue(paths.requests_dir().is_dir())
        self.assertTrue(paths.responses_dir().is_dir())
        self.assertTrue(paths.inbox_dir().is_dir())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_paths -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'ta.paths'`).

- [ ] **Step 3: Реализация**

`ta/paths.py`:
```python
import os
from pathlib import Path


def runtime_dir() -> Path:
    override = os.environ.get("TA_RUNTIME_DIR")
    if override:
        return Path(override)
    return Path.home() / ".claude" / "telegram-approver"


def config_path() -> Path:
    return runtime_dir() / "config.json"


def mode_path() -> Path:
    return runtime_dir() / "mode"


def pid_path() -> Path:
    return runtime_dir() / "daemon.pid"


def state_path() -> Path:
    return runtime_dir() / "state.json"


def log_path() -> Path:
    return runtime_dir() / "daemon.log"


def requests_dir() -> Path:
    return runtime_dir() / "requests"


def responses_dir() -> Path:
    return runtime_dir() / "responses"


def inbox_dir() -> Path:
    return runtime_dir() / "inbox"


def ensure_dirs() -> None:
    for d in (runtime_dir(), requests_dir(), responses_dir(), inbox_dir()):
        d.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_paths -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: runtime paths module"
```

---

## Task 3: `ta/config.py` — конфиг с дефолтами

**Files:**
- Create: `REPO/ta/config.py`
- Test: `REPO/tests/test_config.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_config.py`:
```python
import os
import tempfile
import unittest


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["TA_RUNTIME_DIR"] = self.tmp

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_defaults_when_no_file(self):
        from ta import config
        cfg = config.load_config()
        self.assertEqual(cfg["detail_level"], "abstract")
        self.assertEqual(cfg["approval"]["timeout_seconds"], 1800)
        self.assertFalse(config.is_ready(cfg))

    def test_deep_merge_keeps_defaults(self):
        from ta import config
        config.save_config({"bot_token": "T", "owner_chat_id": 42,
                            "approval": {"timeout_seconds": 60}})
        cfg = config.load_config()
        self.assertEqual(cfg["approval"]["timeout_seconds"], 60)
        self.assertEqual(cfg["approval"]["on_timeout"], "ask")  # default preserved
        self.assertTrue(config.is_ready(cfg))

    def test_save_is_chmod_600(self):
        from ta import config
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        mode = oct(os.stat(config.paths.config_path()).st_mode & 0o777)
        self.assertEqual(mode, "0o600")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_config -v`
Expected: FAIL (`No module named 'ta.config'`).

- [ ] **Step 3: Реализация**

`ta/config.py`:
```python
import json
import os

from ta import paths

DEFAULTS = {
    "bot_token": "",
    "owner_chat_id": 0,
    "detail_level": "abstract",
    "approval": {"timeout_seconds": 1800, "on_timeout": "ask"},
    "auto_mode": {"idle_threshold_seconds": 120},
    "continuation": {"enabled": True, "wait_seconds": 60},
    "notifications": {
        "on_stop": True,
        "on_error": True,
        "on_idle": True,
        "on_session_start": False,
    },
    "daemon_idle_shutdown_seconds": 900,
}


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    p = paths.config_path()
    if not p.exists():
        return json.loads(json.dumps(DEFAULTS))
    try:
        user = json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(DEFAULTS))
    return _deep_merge(DEFAULTS, user)


def save_config(cfg: dict) -> None:
    paths.ensure_dirs()
    p = paths.config_path()
    tmp = p.parent / (p.name + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)
    os.chmod(p, 0o600)


def is_ready(cfg: dict) -> bool:
    return bool(cfg.get("bot_token")) and int(cfg.get("owner_chat_id") or 0) != 0
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_config -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: config load/save with defaults"
```

---

## Task 4: `ta/modes.py` — флаг-режим

**Files:**
- Create: `REPO/ta/modes.py`
- Test: `REPO/tests/test_modes.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_modes.py`:
```python
import os
import tempfile
import unittest


class TestModes(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_default_off(self):
        from ta import modes
        self.assertEqual(modes.get_mode(), "off")

    def test_set_and_get(self):
        from ta import modes
        modes.set_mode("auto")
        self.assertEqual(modes.get_mode(), "auto")

    def test_invalid_raises(self):
        from ta import modes
        with self.assertRaises(ValueError):
            modes.set_mode("banana")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_modes -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/modes.py`:
```python
from ta import paths

VALID = {"off", "on", "auto"}


def get_mode() -> str:
    p = paths.mode_path()
    if not p.exists():
        return "off"
    try:
        m = p.read_text().strip()
    except OSError:
        return "off"
    return m if m in VALID else "off"


def set_mode(mode: str) -> None:
    if mode not in VALID:
        raise ValueError(f"invalid mode: {mode!r} (expected one of {sorted(VALID)})")
    paths.ensure_dirs()
    p = paths.mode_path()
    tmp = p.parent / (p.name + ".tmp")
    tmp.write_text(mode)
    tmp.replace(p)
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_modes -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: mode flag off/on/auto"
```

---

## Task 5: `ta/describe.py` — классификатор действий и уровни детализации

**Files:**
- Create: `REPO/ta/describe.py`
- Test: `REPO/tests/test_describe.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_describe.py`:
```python
import unittest


class TestClassifyBash(unittest.TestCase):
    def test_safe(self):
        from ta.describe import classify_bash
        for c in ["ls -la", "cat f.txt", "git status", "git log --oneline", "grep x f"]:
            self.assertEqual(classify_bash(c), "safe", c)

    def test_dangerous(self):
        from ta.describe import classify_bash
        for c in ["rm -rf build/", "echo x > f", "git push origin main",
                  "mv a b", "pip install requests", "curl -X POST http://x"]:
            self.assertEqual(classify_bash(c), "dangerous", c)


class TestGating(unittest.TestCase):
    def test_gated(self):
        from ta.describe import is_gated
        self.assertTrue(is_gated("Write", {"file_path": "/x"}))
        self.assertTrue(is_gated("Bash", {"command": "rm -rf x"}))

    def test_not_gated(self):
        from ta.describe import is_gated
        self.assertFalse(is_gated("Read", {}))
        self.assertFalse(is_gated("Bash", {"command": "ls"}))


class TestDescribe(unittest.TestCase):
    def test_abstract_hides_details(self):
        from ta.describe import describe_action
        d = describe_action("Bash", {"command": "rm -rf /secret/build"},
                            "abstract", cwd="/Users/x/Projects/data_engineering")
        self.assertIn("🗑", d["text"])
        self.assertIn("data_engineering", d["text"])
        self.assertNotIn("/secret/build", d["text"])

    def test_full_shows_command(self):
        from ta.describe import describe_action
        d = describe_action("Bash", {"command": "rm -rf /secret/build"}, "full")
        self.assertIn("/secret/build", d["text"])

    def test_file_edit_abstract(self):
        from ta.describe import describe_action
        d = describe_action("Write", {"file_path": "/Users/x/proj/secret.py"},
                            "abstract", cwd="/Users/x/proj")
        self.assertIn("✏️", d["text"])
        self.assertNotIn("secret.py", d["text"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_describe -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/describe.py`:
```python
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
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_describe -v`
Expected: PASS (7 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: action classifier + detail levels"
```

---

## Task 6: `ta/idle.py` — простой системы

**Files:**
- Create: `REPO/ta/idle.py`
- Test: `REPO/tests/test_idle.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_idle.py`:
```python
import unittest


class TestIdleParse(unittest.TestCase):
    def test_parses_nanoseconds_to_seconds(self):
        from ta.idle import parse_hid_idle
        sample = '    | |   "HIDIdleTime" = 5000000000\n    | |   "x" = 1\n'
        self.assertAlmostEqual(parse_hid_idle(sample), 5.0, places=3)

    def test_absent_returns_negative(self):
        from ta.idle import parse_hid_idle
        self.assertEqual(parse_hid_idle("nothing here"), -1.0)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_idle -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/idle.py`:
```python
import subprocess


def parse_hid_idle(ioreg_output: str) -> float:
    """Parse HIDIdleTime (nanoseconds) → seconds. -1.0 if absent."""
    for line in ioreg_output.splitlines():
        if "HIDIdleTime" in line:
            parts = line.split("=")
            if len(parts) == 2:
                try:
                    return int(parts[1].strip()) / 1_000_000_000.0
                except ValueError:
                    continue
    return -1.0


def idle_seconds() -> float:
    """Seconds since last keyboard/mouse input (macOS). 0.0 if undetectable
    (fail-safe: treat as active → route to terminal, not Telegram)."""
    try:
        out = subprocess.run(["ioreg", "-c", "IOHIDSystem"],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return 0.0
    val = parse_hid_idle(out)
    return val if val >= 0 else 0.0
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_idle -v`
Expected: PASS (2 tests).

- [ ] **Step 5 (smoke, ручной): проверить на реальной системе**

Run: `python3 -c "import sys; sys.path.insert(0,'/Users/iman/.claude/skills/telegram-approver'); from ta.idle import idle_seconds; print(idle_seconds())"`
Expected: печатает число ≥ 0 (секунды простоя прямо сейчас).

- [ ] **Step 6: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: macOS system idle detection"
```

---

## Task 7: `ta/ipc.py` — спул requests/responses/inbox

**Files:**
- Create: `REPO/ta/ipc.py`
- Test: `REPO/tests/test_ipc.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_ipc.py`:
```python
import os
import tempfile
import unittest


class TestIpc(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_request_roundtrip_and_claim_clears(self):
        from ta import ipc
        rid = ipc.write_request("approval", {"text": "hi"})
        recs = ipc.claim_requests()
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["id"], rid)
        self.assertEqual(recs[0]["payload"]["text"], "hi")
        self.assertEqual(ipc.claim_requests(), [])  # cleared

    def test_response_roundtrip(self):
        from ta import ipc
        ipc.write_response("abc", {"decision": "approve"})
        got = ipc.wait_for_response("abc", timeout=1.0)
        self.assertEqual(got, {"decision": "approve"})

    def test_response_timeout(self):
        from ta import ipc
        self.assertIsNone(ipc.wait_for_response("nope", timeout=0.4))

    def test_inbox_fifo(self):
        from ta import ipc
        ipc.push_inbox("first")
        ipc.push_inbox("second")
        self.assertEqual(ipc.pop_inbox(), "first")
        self.assertEqual(ipc.pop_inbox(), "second")
        self.assertIsNone(ipc.pop_inbox())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_ipc -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/ipc.py`:
```python
import json
import os
import secrets
import time

from ta import paths


def new_id() -> str:
    return secrets.token_urlsafe(9)


def _atomic_write_json(path, obj) -> None:
    tmp = path.parent / (path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False))
    os.replace(tmp, path)


def write_request(req_type: str, payload: dict) -> str:
    paths.ensure_dirs()
    rid = new_id()
    rec = {"id": rid, "type": req_type, "created": time.time(), "payload": payload}
    _atomic_write_json(paths.requests_dir() / f"{rid}.json", rec)
    return rid


def claim_requests() -> list:
    d = paths.requests_dir()
    if not d.exists():
        return []
    out = []
    for f in sorted(d.glob("*.json")):
        try:
            out.append(json.loads(f.read_text()))
        except (json.JSONDecodeError, OSError):
            pass
        f.unlink(missing_ok=True)
    return out


def write_response(rid: str, data: dict) -> None:
    paths.ensure_dirs()
    _atomic_write_json(paths.responses_dir() / f"{rid}.json", data)


def wait_for_response(rid: str, timeout: float, poll: float = 0.3):
    p = paths.responses_dir() / f"{rid}.json"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if p.exists():
            try:
                data = json.loads(p.read_text())
            except (json.JSONDecodeError, OSError):
                time.sleep(poll)
                continue
            p.unlink(missing_ok=True)
            return data
        time.sleep(poll)
    return None


def push_inbox(text: str) -> None:
    paths.ensure_dirs()
    ts = f"{time.time():.6f}"
    _atomic_write_json(paths.inbox_dir() / f"{ts}.json", {"text": text, "ts": ts})


def pop_inbox():
    d = paths.inbox_dir()
    if not d.exists():
        return None
    files = sorted(d.glob("*.json"))
    if not files:
        return None
    f = files[0]
    try:
        rec = json.loads(f.read_text())
    except (json.JSONDecodeError, OSError):
        f.unlink(missing_ok=True)
        return None
    f.unlink(missing_ok=True)
    return rec.get("text")


def wait_inbox(timeout: float, poll: float = 0.3):
    deadline = time.time() + timeout
    while time.time() < deadline:
        msg = pop_inbox()
        if msg is not None:
            return msg
        time.sleep(poll)
    return None
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_ipc -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: filesystem IPC spool (requests/responses/inbox)"
```

---

## Task 8: `ta/telegram.py` — обёртка Bot API

**Files:**
- Create: `REPO/ta/telegram.py`
- Test: `REPO/tests/test_telegram.py`

- [ ] **Step 1: Написать падающий тест** (только чистые функции; сеть не трогаем)

`tests/test_telegram.py`:
```python
import unittest


class TestTelegramPure(unittest.TestCase):
    def test_inline_keyboard_shape(self):
        from ta.telegram import build_inline_keyboard
        kb = build_inline_keyboard([[("A", "pick:1:0"), ("B", "pick:1:1")]])
        self.assertEqual(kb["inline_keyboard"][0][0], {"text": "A", "callback_data": "pick:1:0"})

    def test_parse_callback(self):
        from ta.telegram import parse_update
        up = {"update_id": 7, "callback_query": {"id": "c1", "data": "approve:xyz",
              "message": {"chat": {"id": 55}}}}
        n = parse_update(up)
        self.assertEqual((n["kind"], n["chat_id"], n["data"], n["update_id"]),
                         ("callback", 55, "approve:xyz", 7))

    def test_parse_message_and_command(self):
        from ta.telegram import parse_update
        m = parse_update({"update_id": 8, "message": {"chat": {"id": 55}, "text": "hello"}})
        self.assertEqual((m["kind"], m["text"]), ("message", "hello"))
        c = parse_update({"update_id": 9, "message": {"chat": {"id": 55}, "text": "/stop"}})
        self.assertEqual(c["kind"], "command")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_telegram -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/telegram.py`:
```python
import json
import urllib.parse
import urllib.request

API = "https://api.telegram.org/bot{token}/{method}"


def build_inline_keyboard(rows) -> dict:
    return {"inline_keyboard": [
        [{"text": t, "callback_data": d} for (t, d) in row] for row in rows]}


def parse_update(update: dict) -> dict:
    if "callback_query" in update:
        cq = update["callback_query"]
        return {"kind": "callback",
                "chat_id": cq.get("message", {}).get("chat", {}).get("id"),
                "data": cq.get("data", ""),
                "callback_id": cq.get("id"),
                "update_id": update.get("update_id")}
    if "message" in update:
        msg = update["message"]
        text = msg.get("text", "") or ""
        return {"kind": "command" if text.startswith("/") else "message",
                "chat_id": msg.get("chat", {}).get("id"),
                "text": text,
                "update_id": update.get("update_id")}
    return {"kind": "other", "chat_id": None, "update_id": update.get("update_id")}


class TelegramClient:
    def __init__(self, token: str):
        self.token = token

    def _call(self, method: str, params: dict, timeout: float = 35.0) -> dict:
        url = API.format(token=self.token, method=method)
        encoded = urllib.parse.urlencode(
            {k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
             for k, v in params.items()}).encode()
        req = urllib.request.Request(url, data=encoded)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())

    def send_message(self, chat_id, text: str, buttons=None):
        params = {"chat_id": chat_id, "text": text}
        if buttons is not None:
            params["reply_markup"] = build_inline_keyboard(buttons)
        res = self._call("sendMessage", params, timeout=15)
        return res.get("result", {}).get("message_id")

    def get_updates(self, offset: int, timeout: int = 25) -> list:
        res = self._call("getUpdates", {"offset": offset, "timeout": timeout},
                         timeout=timeout + 10)
        return res.get("result", [])

    def answer_callback_query(self, callback_id, text: str = "") -> None:
        try:
            self._call("answerCallbackQuery",
                       {"callback_query_id": callback_id, "text": text}, timeout=10)
        except Exception:
            pass
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_telegram -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: Telegram Bot API wrapper (urllib)"
```

---

# Milestone B — Демон

## Task 9: `daemon.py` — pid-lock, роутинг, отправка, цикл

**Files:**
- Create: `REPO/daemon.py`
- Test: `REPO/tests/test_daemon.py`

- [ ] **Step 1: Написать падающий тест** (используем фейковый клиент; сеть не трогаем)

`tests/test_daemon.py`:
```python
import os
import sys
import tempfile
import unittest

sys.path.insert(0, "/Users/iman/.claude/skills/telegram-approver")


class FakeClient:
    def __init__(self):
        self.sent = []
        self.answered = []
    def send_message(self, chat_id, text, buttons=None):
        self.sent.append({"chat_id": chat_id, "text": text, "buttons": buttons})
        return 1
    def answer_callback_query(self, cid, text=""):
        self.answered.append(cid)
    def get_updates(self, offset, timeout=2):
        return []


class TestDaemon(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_singleton_lock(self):
        import daemon
        self.assertTrue(daemon.acquire_singleton())
        self.assertFalse(daemon.acquire_singleton())  # already held by live pid
        daemon.release_singleton()

    def test_owner_callback_writes_response(self):
        import daemon
        from ta import ipc
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "callback", "chat_id": 55, "data": "approve:R1", "callback_id": "c"}
        daemon.route_update(norm, FakeClient(), cfg)
        self.assertEqual(ipc.wait_for_response("R1", 1.0), {"decision": "approve"})

    def test_non_owner_ignored(self):
        import daemon
        from ta import ipc
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "callback", "chat_id": 999, "data": "approve:R2", "callback_id": "c"}
        daemon.route_update(norm, FakeClient(), cfg)
        self.assertIsNone(ipc.wait_for_response("R2", 0.3))

    def test_process_approval_sends_buttons(self):
        import daemon
        fc = FakeClient()
        daemon.process_request(
            {"id": "R3", "type": "approval", "payload": {"text": "⚠️ act"}}, fc, {"owner_chat_id": 55})
        self.assertEqual(len(fc.sent), 1)
        self.assertIsNotNone(fc.sent[0]["buttons"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_daemon -v`
Expected: FAIL (`No module named 'daemon'`).

- [ ] **Step 3: Реализация**

`daemon.py`:
```python
#!/usr/bin/env python3
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ta import config as cfgmod
from ta import ipc, paths
from ta.telegram import TelegramClient, parse_update


def log(msg: str) -> None:
    try:
        with open(paths.log_path(), "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def acquire_singleton() -> bool:
    paths.ensure_dirs()
    p = paths.pid_path()
    if p.exists():
        try:
            old = int(p.read_text().strip())
            os.kill(old, 0)
            return False  # a live process holds it
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            pass  # stale → take over
    try:
        fd = os.open(str(p), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except OSError:
        return False


def release_singleton() -> None:
    try:
        paths.pid_path().unlink(missing_ok=True)
    except OSError:
        pass


def _handle_callback(data: str) -> None:
    parts = data.split(":")
    if len(parts) >= 2 and parts[0] in ("approve", "deny"):
        ipc.write_response(parts[1], {"decision": parts[0]})
    elif len(parts) >= 3 and parts[0] == "pick":
        try:
            ipc.write_response(parts[1], {"decision": "pick", "index": int(parts[2])})
        except ValueError:
            pass


def _handle_command(text, client, cfg) -> None:
    cmd = text.split()[0].lower() if text.split() else ""
    owner = cfg.get("owner_chat_id")
    if cmd == "/status":
        client.send_message(owner, "🤖 Telegram Approver активен.")
    elif cmd == "/stop":
        client.send_message(owner, "🛑 Останавливаю демон.")
        release_singleton()
        os._exit(0)
    elif cmd in ("/help", "/start"):
        client.send_message(owner,
            "Кнопки — аппрув действий. Текстом — новая инструкция для Claude.")


def route_update(norm, client, cfg) -> None:
    if norm.get("chat_id") != int(cfg.get("owner_chat_id") or 0):
        log(f"ignored non-owner chat {norm.get('chat_id')}")
        return
    if norm["kind"] == "callback":
        client.answer_callback_query(norm.get("callback_id"), "принято")
        _handle_callback(norm.get("data", ""))
    elif norm["kind"] == "message":
        ipc.push_inbox(norm.get("text", ""))
    elif norm["kind"] == "command":
        _handle_command(norm.get("text", ""), client, cfg)


def process_request(rec, client, cfg) -> None:
    rid, rtype, payload = rec["id"], rec["type"], rec.get("payload", {})
    owner = cfg.get("owner_chat_id")
    if rtype == "notify":
        client.send_message(owner, payload.get("text", "(пусто)"))
    elif rtype == "approval":
        buttons = [[("✅ Разрешить", f"approve:{rid}"), ("❌ Запретить", f"deny:{rid}")]]
        client.send_message(owner, payload.get("text", "Запрос"), buttons=buttons)
    elif rtype == "question":
        opts = payload.get("options", [])
        buttons = [[(o, f"pick:{rid}:{i}")] for i, o in enumerate(opts)]
        client.send_message(owner, payload.get("text", "Вопрос"), buttons=buttons)


def _sessions_active() -> bool:
    p = paths.state_path()
    if not p.exists():
        return False
    try:
        return bool(json.loads(p.read_text()).get("sessions"))
    except (json.JSONDecodeError, OSError):
        return False


def one_iteration(state, client, cfg) -> None:
    try:
        updates = client.get_updates(state["offset"], timeout=2)
    except Exception as e:
        log(f"get_updates error: {e}")
        updates = []
    for up in updates:
        norm = parse_update(up)
        if norm.get("update_id") is not None:
            state["offset"] = norm["update_id"] + 1
        route_update(norm, client, cfg)
    for rec in ipc.claim_requests():
        try:
            process_request(rec, client, cfg)
            state["last_activity"] = time.time()
        except Exception as e:
            log(f"process_request error: {e}")


def main() -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("config not ready", file=sys.stderr)
        return 1
    if not acquire_singleton():
        print("daemon already running", file=sys.stderr)
        return 0
    client = TelegramClient(cfg["bot_token"])
    state = {"offset": 0, "last_activity": time.time()}
    idle_shutdown = cfg.get("daemon_idle_shutdown_seconds", 900)
    log("daemon started")
    try:
        while True:
            one_iteration(state, client, cfg)
            pending = any(paths.requests_dir().glob("*.json"))
            if not _sessions_active() and not pending:
                if time.time() - state["last_activity"] > idle_shutdown:
                    log("idle shutdown")
                    break
            time.sleep(0.5)
    finally:
        release_singleton()
        log("daemon stopped")
    return 0


def self_test() -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("config not ready (run setup first)", file=sys.stderr)
        return 1
    mid = TelegramClient(cfg["bot_token"]).send_message(
        cfg["owner_chat_id"], "✅ self-test: связь с ботом работает")
    print(f"sent message_id={mid}")
    return 0


if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else main())
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_daemon -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: daemon loop, routing, singleton lock"
```

---

# Milestone C — Хуки

## Task 10: `ta/hookcommon.py` — вся логика хуков

**Files:**
- Create: `REPO/ta/hookcommon.py`
- Test: `REPO/tests/test_hookcommon.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_hookcommon.py`:
```python
import os
import tempfile
import unittest


class TestDecideTarget(unittest.TestCase):
    def test_matrix(self):
        from ta.hookcommon import decide_target
        self.assertEqual(decide_target("off", 999, 120), "passthrough")
        self.assertEqual(decide_target("on", 0, 120), "telegram")
        self.assertEqual(decide_target("auto", 5, 120), "terminal")   # at desk
        self.assertEqual(decide_target("auto", 300, 120), "telegram")  # away


class TestPreOutputs(unittest.TestCase):
    def test_builders(self):
        from ta.hookcommon import pre_ask, pre_allow, pre_deny
        self.assertEqual(pre_ask()["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertEqual(pre_allow("r")["hookSpecificOutput"]["permissionDecision"], "allow")
        self.assertEqual(pre_deny("r")["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_answer_reason_contains_choice(self):
        from ta.hookcommon import answer_reason
        self.assertIn("Вариант B", answer_reason("Q?", "Вариант B"))


class TestRunPretoolPassthroughWhenOff(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_mode_off_returns_ask(self):
        from ta.hookcommon import run_pretooluse
        out = run_pretooluse({"tool_name": "Write", "tool_input": {"file_path": "/x"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")


class TestRunStop(unittest.TestCase):
    def setUp(self):
        os.environ["TA_RUNTIME_DIR"] = tempfile.mkdtemp()
        os.environ["TA_NO_DAEMON"] = "1"  # do not spawn a real daemon in tests
        from ta import config, modes
        config.save_config({"bot_token": "T", "owner_chat_id": 1})
        modes.set_mode("on")

    def tearDown(self):
        os.environ.pop("TA_RUNTIME_DIR", None)

    def test_injects_inbox_message(self):
        from ta import ipc
        from ta import hookcommon
        ipc.push_inbox("сделай X")
        out = hookcommon.run_stop({"stop_hook_active": True})
        self.assertEqual(out, {"decision": "block", "reason": "сделай X"})

    def test_no_message_no_block(self):
        from ta import hookcommon
        out = hookcommon.run_stop({"stop_hook_active": True})
        self.assertIsNone(out)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_hookcommon -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/hookcommon.py`:
```python
import json
import os
import subprocess
import sys

from ta import config as cfgmod
from ta import describe, idle, ipc, modes, paths


# ---------- IO helpers ----------

def read_input() -> dict:
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return {}


def emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj))


def repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------- routing ----------

def decide_target(mode: str, idle_seconds: float, threshold: float) -> str:
    if mode == "on":
        return "telegram"
    if mode == "auto":
        return "telegram" if idle_seconds >= threshold else "terminal"
    return "passthrough"  # off / unknown


def ensure_daemon() -> None:
    if os.environ.get("TA_NO_DAEMON"):  # test guard: never spawn during unit tests
        return
    p = paths.pid_path()
    if p.exists():
        try:
            os.kill(int(p.read_text().strip()), 0)
            return
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            pass
    try:
        subprocess.Popen([sys.executable, os.path.join(repo_root(), "daemon.py")],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


# ---------- PreToolUse ----------

def _pre(decision, reason=""):
    out = {"hookEventName": "PreToolUse", "permissionDecision": decision}
    if reason:
        out["permissionDecisionReason"] = reason
    return {"hookSpecificOutput": out}


def pre_ask():
    return _pre("ask")


def pre_allow(reason=""):
    return _pre("allow", reason)


def pre_deny(reason=""):
    return _pre("deny", reason)


def answer_reason(question_text: str, chosen: str) -> str:
    return ("Пользователь ответил на этот вопрос удалённо через Telegram. "
            f"Его выбор: «{chosen}». Считай это ответом пользователя и продолжай "
            "работу на его основе; не вызывай AskUserQuestion повторно по этому вопросу.")


def _question_payload(tool_input: dict):
    lines, options = [], []
    for q in tool_input.get("questions", []):
        lines.append("❓ " + q.get("question", ""))
        for opt in q.get("options", []):
            options.append(opt.get("label", ""))
    return ("\n".join(lines) if lines else "Вопрос от Claude"), options


def run_pretooluse(data: dict):
    tool_name = data.get("tool_name", "")
    tool_input = data.get("tool_input", {}) or {}
    cwd = data.get("cwd")

    mode = modes.get_mode()
    if mode == "off":
        return pre_ask()

    is_question = tool_name == "AskUserQuestion"
    if not is_question and not describe.is_gated(tool_name, tool_input):
        return pre_ask()

    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        return pre_ask()

    threshold = cfg["auto_mode"]["idle_threshold_seconds"]
    target = decide_target(mode, idle.idle_seconds(), threshold)
    if target != "telegram":
        return pre_ask()

    ensure_daemon()
    timeout = cfg["approval"]["timeout_seconds"]

    if is_question:
        text, options = _question_payload(tool_input)
        if not options:
            return pre_ask()
        rid = ipc.write_request("question", {"text": text, "options": options})
        resp = ipc.wait_for_response(rid, timeout)
        if resp is None:
            return pre_ask()
        idx = resp.get("index", 0)
        chosen = options[idx] if 0 <= idx < len(options) else options[0]
        return pre_deny(answer_reason(text, chosen))

    desc = describe.describe_action(tool_name, tool_input, cfg["detail_level"], cwd)
    rid = ipc.write_request("approval", {"text": "⚠️ Запрос на действие:\n" + desc["text"]})
    resp = ipc.wait_for_response(rid, timeout)
    if resp is None:
        return pre_ask()
    if resp.get("decision") == "approve":
        return pre_allow("Разрешено пользователем через Telegram")
    return pre_deny("Запрещено пользователем через Telegram")


# ---------- Notification ----------

def run_notification(data: dict):
    if modes.get_mode() == "off":
        return None
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg) or not cfg["notifications"].get("on_idle", True):
        return None
    ensure_daemon()
    ipc.write_request("notify", {"text": "🔔 " + data.get("message", "Claude ждёт внимания")})
    return None


# ---------- Stop ----------

def _last_assistant_summary(path, limit=200):
    if not path or not os.path.exists(path):
        return "(готово)"
    last = ""
    try:
        with open(path) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("type") == "assistant":
                    content = rec.get("message", {}).get("content", [])
                    texts = [c.get("text", "") for c in content
                             if isinstance(c, dict) and c.get("type") == "text"]
                    if texts:
                        last = " ".join(texts)
    except OSError:
        return "(готово)"
    last = last.strip().replace("\n", " ")
    return (last[:limit] + "…") if len(last) > limit else (last or "(готово)")


def run_stop(data: dict):
    if modes.get_mode() == "off":
        return None
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        return None
    ensure_daemon()
    if cfg["notifications"].get("on_stop", True):
        summary = _last_assistant_summary(data.get("transcript_path"))
        ipc.write_request("notify", {"text": "✅ Готово. " + summary})
    cont = cfg["continuation"]
    if not cont.get("enabled", True):
        return None
    msg = ipc.pop_inbox()
    if msg is None and not data.get("stop_hook_active") and cont.get("wait_seconds", 0) > 0:
        msg = ipc.wait_inbox(cont["wait_seconds"])
    if msg:
        return {"decision": "block", "reason": msg}
    return None


# ---------- Session ----------

def _load_state():
    p = paths.state_path()
    if not p.exists():
        return {"sessions": {}}
    try:
        return json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {"sessions": {}}


def _save_state(st):
    paths.ensure_dirs()
    p = paths.state_path()
    tmp = p.parent / (p.name + ".tmp")
    tmp.write_text(json.dumps(st))
    os.replace(tmp, p)


def run_session(data: dict, event: str):
    if modes.get_mode() == "off":
        return None
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        return None
    sid = data.get("session_id", "unknown")
    if event == "start":
        ensure_daemon()
        st = _load_state()
        st.setdefault("sessions", {})[sid] = data.get("cwd", "")
        _save_state(st)
        if cfg["notifications"].get("on_session_start", False):
            ipc.write_request("notify", {"text": "🟢 Сессия Claude началась"})
    elif event == "end":
        st = _load_state()
        st.get("sessions", {}).pop(sid, None)
        _save_state(st)
    return None
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_hookcommon -v`
Expected: PASS (6 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: hook logic (pretooluse/notification/stop/session)"
```

---

## Task 11: Хук-шимы в `hooks/`

**Files:**
- Create: `REPO/hooks/pretooluse.py`, `REPO/hooks/notification.py`, `REPO/hooks/stop.py`, `REPO/hooks/session.py`
- Test: `REPO/tests/test_hook_shims.py`

- [ ] **Step 1: Написать падающий тест** (запускаем шим как процесс со stdin, режим off → `ask`)

`tests/test_hook_shims.py`:
```python
import json
import os
import subprocess
import tempfile
import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


class TestShims(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()  # mode defaults to off
        self.env["TA_NO_DAEMON"] = "1"

    def test_pretooluse_off_emits_ask(self):
        proc = subprocess.run(
            ["python3", os.path.join(REPO, "hooks", "pretooluse.py")],
            input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": "/x"}}),
            capture_output=True, text=True, env=self.env, timeout=15)
        out = json.loads(proc.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_stop_off_no_output(self):
        proc = subprocess.run(
            ["python3", os.path.join(REPO, "hooks", "stop.py")],
            input=json.dumps({"stop_hook_active": True}),
            capture_output=True, text=True, env=self.env, timeout=15)
        self.assertEqual(proc.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_hook_shims -v`
Expected: FAIL (файлов шимов нет).

- [ ] **Step 3: Реализация шимов**

`hooks/pretooluse.py`:
```python
#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_pretooluse

out = run_pretooluse(read_input())
if out is not None:
    emit(out)
```

`hooks/notification.py`:
```python
#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_notification

out = run_notification(read_input())
if out is not None:
    emit(out)
```

`hooks/stop.py`:
```python
#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import emit, read_input, run_stop

out = run_stop(read_input())
if out is not None:
    emit(out)
```

`hooks/session.py`:
```python
#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ta.hookcommon import read_input, run_session

data = read_input()
event = "start" if data.get("hook_event_name") == "SessionStart" else "end"
run_session(data, event)
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_hook_shims -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: thin hook shims"
```

---

# Milestone D — Установка, скилл, приёмка

## Task 12: `ta/install.py` — merge/unmerge хуков в settings.json

**Files:**
- Create: `REPO/ta/install.py`
- Test: `REPO/tests/test_install.py`

- [ ] **Step 1: Написать падающий тест**

`tests/test_install.py`:
```python
import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


class TestMerge(unittest.TestCase):
    def test_adds_all_events(self):
        from ta.install import merge_hooks_into_settings
        s = merge_hooks_into_settings({}, REPO)
        for ev in ("PreToolUse", "Notification", "Stop", "SessionStart", "SessionEnd"):
            self.assertIn(ev, s["hooks"])

    def test_idempotent(self):
        from ta.install import merge_hooks_into_settings
        s1 = merge_hooks_into_settings({}, REPO)
        s2 = merge_hooks_into_settings(s1, REPO)
        self.assertEqual(len(s2["hooks"]["PreToolUse"]), 1)

    def test_preserves_existing_unrelated_hook(self):
        from ta.install import merge_hooks_into_settings
        existing = {"hooks": {"PreToolUse": [{"matcher": "Foo",
                    "hooks": [{"type": "command", "command": "/other/thing.sh"}]}]}}
        s = merge_hooks_into_settings(existing, REPO)
        cmds = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertIn("/other/thing.sh", cmds)
        self.assertTrue(any("pretooluse.py" in c for c in cmds))

    def test_unmerge_removes_ours_keeps_others(self):
        from ta.install import merge_hooks_into_settings, unmerge_hooks_from_settings
        s = merge_hooks_into_settings(
            {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "/x.sh"}]}]}}, REPO)
        s = unmerge_hooks_from_settings(s, REPO)
        cmds = [h["command"] for e in s["hooks"].get("Stop", []) for h in e["hooks"]]
        self.assertIn("/x.sh", cmds)
        self.assertFalse(any("stop.py" in c and REPO in c for c in cmds))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_install -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`ta/install.py`:
```python
import json
import os
import sys
from pathlib import Path

# (event, matcher_or_None, script, timeout_or_None)
# PreToolUse timeout must exceed approval.timeout_seconds (default 1800) → 1900.
# Stop timeout must exceed continuation.wait_seconds (default 60) → 120.
HOOK_SPECS = [
    ("PreToolUse", "Bash|Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion", "pretooluse.py", 1900),
    ("Notification", None, "notification.py", None),
    ("Stop", None, "stop.py", 120),
    ("SessionStart", None, "session.py", None),
    ("SessionEnd", None, "session.py", None),
]


def _our_command(repo_dir: str, script: str) -> str:
    return f"{sys.executable} {os.path.join(repo_dir, 'hooks', script)}"


def _entry_is_ours(entry: dict, repo_dir: str) -> bool:
    marker = os.path.join(repo_dir, "hooks")
    return any(marker in h.get("command", "") for h in entry.get("hooks", []))


def merge_hooks_into_settings(settings: dict, repo_dir: str) -> dict:
    settings = json.loads(json.dumps(settings))
    hooks = settings.setdefault("hooks", {})
    for event, matcher, script, timeout in HOOK_SPECS:
        entries = [e for e in hooks.get(event, []) if not _entry_is_ours(e, repo_dir)]
        cmd = {"type": "command", "command": _our_command(repo_dir, script)}
        if timeout:
            cmd["timeout"] = timeout
        block = {"hooks": [cmd]}
        if matcher:
            block["matcher"] = matcher
        entries.append(block)
        hooks[event] = entries
    return settings


def unmerge_hooks_from_settings(settings: dict, repo_dir: str) -> dict:
    settings = json.loads(json.dumps(settings))
    hooks = settings.get("hooks", {})
    for event in list(hooks.keys()):
        hooks[event] = [e for e in hooks[event] if not _entry_is_ours(e, repo_dir)]
        if not hooks[event]:
            del hooks[event]
    return settings


def settings_path() -> Path:
    return Path.home() / ".claude" / "settings.json"


def read_settings() -> dict:
    p = settings_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def write_settings_with_backup(settings: dict) -> None:
    p = settings_path()
    if p.exists():
        backup = p.parent / "settings.json.ta-backup"
        backup.write_text(p.read_text())
    tmp = p.parent / "settings.json.tmp"
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False))
    os.replace(tmp, p)
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_install -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: settings.json hook merge/unmerge"
```

---

## Task 13: `manage.py` — CLI управления и установщик

**Files:**
- Create: `REPO/manage.py`
- Test: `REPO/tests/test_manage.py`

- [ ] **Step 1: Написать падающий тест** (проверяем не-сетевые подкоманды через subprocess)

`tests/test_manage.py`:
```python
import json
import os
import subprocess
import tempfile
import unittest

REPO = "/Users/iman/.claude/skills/telegram-approver"


class TestManage(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        self.env["TA_RUNTIME_DIR"] = tempfile.mkdtemp()

        self.env["TA_NO_DAEMON"] = "1"

    def _run(self, *args):
        return subprocess.run(["python3", os.path.join(REPO, "manage.py"), *args],
                              capture_output=True, text=True, env=self.env, timeout=15)

    def test_mode_set_and_status(self):
        self._run("mode", "auto")
        with open(os.path.join(self.env["TA_RUNTIME_DIR"], "mode")) as f:
            self.assertEqual(f.read().strip(), "auto")

    def test_detail_set(self):
        # seed a config so save works
        self._run("mode", "off")
        self._run("detail", "full")
        cfg = json.load(open(os.path.join(self.env["TA_RUNTIME_DIR"], "config.json")))
        self.assertEqual(cfg["detail_level"], "full")

    def test_invalid_mode_exit_nonzero(self):
        self.assertNotEqual(self._run("mode", "banana").returncode, 0)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Запустить — упадёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_manage -v`
Expected: FAIL.

- [ ] **Step 3: Реализация**

`manage.py`:
```python
#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ta import config as cfgmod
from ta import install, modes, paths
from ta.telegram import TelegramClient


def cmd_mode(args) -> int:
    if not args:
        print(modes.get_mode()); return 0
    try:
        modes.set_mode(args[0])
    except ValueError as e:
        print(str(e), file=sys.stderr); return 2
    print(f"mode = {args[0]}")
    return 0


def cmd_detail(args) -> int:
    if not args or args[0] not in ("abstract", "medium", "full"):
        print("usage: detail abstract|medium|full", file=sys.stderr); return 2
    cfg = cfgmod.load_config()
    cfg["detail_level"] = args[0]
    cfgmod.save_config(cfg)
    print(f"detail_level = {args[0]}")
    return 0


def cmd_status(_args) -> int:
    cfg = cfgmod.load_config()
    print(f"mode         : {modes.get_mode()}")
    print(f"detail_level : {cfg['detail_level']}")
    print(f"configured   : {cfgmod.is_ready(cfg)}")
    p = paths.pid_path()
    alive = False
    if p.exists():
        try:
            os.kill(int(p.read_text().strip()), 0); alive = True
        except (ValueError, ProcessLookupError, PermissionError, OSError):
            alive = False
    print(f"daemon       : {'running' if alive else 'stopped'}")
    return 0


def cmd_stop(_args) -> int:
    p = paths.pid_path()
    if not p.exists():
        print("daemon not running"); return 0
    try:
        os.kill(int(p.read_text().strip()), 15)
        print("sent stop signal")
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        print("daemon not running")
    return 0


def cmd_selftest(_args) -> int:
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        print("not configured — run: manage.py setup", file=sys.stderr); return 1
    mid = TelegramClient(cfg["bot_token"]).send_message(
        cfg["owner_chat_id"], "✅ self-test: связь работает")
    print(f"sent message_id={mid}")
    return 0


def cmd_install_hooks(_args) -> int:
    repo = os.path.dirname(os.path.abspath(__file__))
    s = install.merge_hooks_into_settings(install.read_settings(), repo)
    install.write_settings_with_backup(s)
    print(f"hooks installed into {install.settings_path()} (backup: settings.json.ta-backup)")
    return 0


def cmd_uninstall(_args) -> int:
    repo = os.path.dirname(os.path.abspath(__file__))
    s = install.unmerge_hooks_from_settings(install.read_settings(), repo)
    install.write_settings_with_backup(s)
    modes.set_mode("off")
    print("hooks removed; mode set to off")
    return 0


def cmd_setup(_args) -> int:
    """Interactive install. Run by Claude with the user during onboarding."""
    print("=== Telegram Approver setup ===")
    print("1) Открой @BotFather в Telegram → /newbot → скопируй токен.")
    token = input("Вставь токен бота: ").strip()
    print("2) Напиши своему боту любое сообщение (например /start), затем нажми Enter.")
    input("   Нажми Enter когда написал боту... ")
    client = TelegramClient(token)
    updates = client.get_updates(0, timeout=2)
    chat_id = None
    for up in reversed(updates):
        msg = up.get("message") or up.get("callback_query", {}).get("message")
        if msg:
            chat_id = msg.get("chat", {}).get("id")
            break
    if not chat_id:
        print("Не удалось определить chat_id. Напиши боту и запусти setup снова.",
              file=sys.stderr)
        return 1
    cfg = cfgmod.load_config()
    cfg["bot_token"] = token
    cfg["owner_chat_id"] = chat_id
    cfgmod.save_config(cfg)
    modes.set_mode("off")
    print(f"Определён chat_id = {chat_id}. Отправляю тестовое сообщение...")
    if cmd_selftest([]) != 0:
        return 1
    cmd_install_hooks([])
    print("Готово. Скажи Claude «включи пульт» когда будешь уходить.")
    return 0


COMMANDS = {
    "mode": cmd_mode, "detail": cmd_detail, "status": cmd_status,
    "stop": cmd_stop, "self-test": cmd_selftest, "install-hooks": cmd_install_hooks,
    "uninstall": cmd_uninstall, "setup": cmd_setup,
}


def main(argv) -> int:
    if not argv or argv[0] not in COMMANDS:
        print(f"usage: manage.py [{' | '.join(COMMANDS)}]", file=sys.stderr)
        return 2
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

- [ ] **Step 4: Запустить — пройдёт**

Run: `PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest tests.test_manage -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: manage.py CLI + interactive setup"
```

---

## Task 14: `SKILL.md` — скилл

**Files:**
- Create: `REPO/SKILL.md`

- [ ] **Step 1: Написать SKILL.md**

`SKILL.md`:
```markdown
---
name: telegram-approver
description: Remote-control Claude Code from Telegram — approve/deny actions, answer choice questions, and send follow-up instructions when away from the keyboard. Use when the user says they are leaving or returning to the computer, asks to enable/disable remote approval, wants to toggle the Telegram approver (on/off/auto), check its status, run first-time setup, or stop the daemon.
---

# Telegram Approver

Удалённый пульт для Claude Code через Telegram. Аппрув действий кнопками,
ответы на выбор, пуши статуса, продолжение задач из чата. По умолчанию ВЫКЛЮЧЕН.

**Дом:** `~/.claude/skills/telegram-approver` (обозначается ниже как REPO).
Все команды запускать через `python3` (нужен 3.11+).

## Когда что делать

- **Первая настройка** (нет бота/токена): выполни
  `python3 REPO/manage.py setup` и проведи пользователя по шагам (создать бота
  у @BotFather, написать боту, получить chat_id, тест, установка хуков).
- **Пользователь уходит от компа / просит «включи пульт»:**
  `python3 REPO/manage.py mode on`  (или `auto` — эскалация только когда он реально отошёл).
- **Пользователь вернулся / «выключи»:** `python3 REPO/manage.py mode off`.
- **Статус:** `python3 REPO/manage.py status`.
- **Проверить связь:** `python3 REPO/manage.py self-test`.
- **Остановить демон:** `python3 REPO/manage.py stop`.
- **Приватность (что уходит в TG):** `python3 REPO/manage.py detail abstract|medium|full`.
- **Полностью удалить хуки:** `python3 REPO/manage.py uninstall`.

Замени `REPO` на `/Users/iman/.claude/skills/telegram-approver`.

## Режимы

- `off` — всё как обычно в терминале, Telegram молчит (дефолт).
- `on` — все значимые действия уходят на аппрув в Telegram.
- `auto` — за компом (был активен < 2 мин) → терминал; отошёл → Telegram.

## Заметки

- Токен лежит в `~/.claude/telegram-approver/config.json` (chmod 600), не в git.
- По тайм-ауту ответа ничего не решается автоматически — откат на терминал.
- Демон стартует сам при первом хуке и гаснет после простоя.
```

- [ ] **Step 2: Проверить, что скилл виден Claude Code**

Run: `ls /Users/iman/.claude/skills/telegram-approver/SKILL.md && head -4 /Users/iman/.claude/skills/telegram-approver/SKILL.md`
Expected: файл существует, frontmatter с `name: telegram-approver`.
(В новой сессии Claude Code скилл `telegram-approver` появится в списке доступных.)

- [ ] **Step 3: Коммит**

```bash
git -C /Users/iman/.claude/skills/telegram-approver add -A && git -C /Users/iman/.claude/skills/telegram-approver commit -m "feat: SKILL.md — telegram-approver skill"
```

---

## Task 15: Полный прогон тестов + живая приёмка

**Files:** нет (проверка).

- [ ] **Step 1: Прогнать все юнит-тесты**

Run:
```bash
PYTHONPATH=/Users/iman/.claude/skills/telegram-approver python3 -m unittest discover -s /Users/iman/.claude/skills/telegram-approver/tests -t /Users/iman/.claude/skills/telegram-approver -v
```
Expected: все тесты PASS (paths, config, modes, describe, idle, ipc, telegram, daemon, hookcommon, hook_shims, install, manage).

- [ ] **Step 2: Живая настройка (с пользователем, нужен реальный токен)**

Run: `python3 /Users/iman/.claude/skills/telegram-approver/manage.py setup`
Действия пользователя: создать бота у @BotFather, прислать токен, написать боту `/start`.
Expected: приходит «✅ self-test: связь работает»; хуки прописаны в `~/.claude/settings.json`; создан бэкап `settings.json.ta-backup`.

- [ ] **Step 3: Живой тест аппрува (режим on)**

Действия:
1. `python3 /Users/iman/.claude/skills/telegram-approver/manage.py mode on`
2. В **новой** сессии Claude Code (чтобы подхватились хуки) попросить Claude создать файл (`Write`).
Expected: в Telegram приходит «⚠️ Запрос на действие: ✏️ Изменить файл (проект …)» с кнопками; нажатие **✅ Разрешить** → Claude создаёт файл; **❌ Запретить** → Claude получает отказ.

- [ ] **Step 4: Живой тест ответа на выбор**

Действие: спровоцировать `AskUserQuestion` (например, попросить Claude уточнить выбор).
Expected: варианты приходят кнопками; выбор с телефона → Claude продолжает с выбранным вариантом.

- [ ] **Step 5: Живой тест продолжения (новая задача из чата)**

Действие: дождаться завершения хода Claude при `mode on`.
Expected: приходит «✅ Готово. …»; отправка текстом новой инструкции в течение `wait_seconds` (60с) → Claude продолжает с ней.

- [ ] **Step 6: Живой тест auto-режима**

Действия: `manage.py mode auto`; не трогать мышь/клавиатуру > 2 мин, затем спровоцировать действие.
Expected: за компом действие идёт в терминал; после простоя > 2 мин — эскалация в Telegram.

- [ ] **Step 7: Выключение**

Run: `python3 /Users/iman/.claude/skills/telegram-approver/manage.py mode off`
Expected: `status` показывает `mode: off`; последующие действия не уходят в Telegram.

---

## Примечания и допущения

- **Формат транскрипта** (`_last_assistant_summary`): предполагается JSONL с записями `{"type":"assistant","message":{"content":[{"type":"text","text":...}]}}`. При другом формате саммари деградирует до «(готово)» — не критично.
- **Перехват `AskUserQuestion`** возвращает ответ через `deny` + текст-инструкцию (PreToolUse не умеет инъецировать результат инструмента). Рабочий обходной путь; проверяется в Task 15 Step 4.
- **Гонки записи `state.json`** при нескольких одновременных сессиях возможны, но для личного использования пренебрежимы (YAGNI; при необходимости добавить файловый лок).
- **Только macOS** для детекта простоя (`ioreg`); на других ОС `idle_seconds()` вернёт 0 → режим `auto` будет вести себя как «всегда терминал». Режимы `on`/`off` кросс-платформенны.
- **Тайм-ауты хуков** в settings.json: PreToolUse 1900с (> approval.timeout 1800), Stop 120с (> continuation.wait 60). При изменении конфига синхронизировать вручную или переустановить хуки.
- **Риск: потолок тайм-аута хука в харнессе.** Если версия Claude Code ограничивает максимальный тайм-аут хука ниже 1800с, окно аппрува фактически укоротится (по истечении хук убивается → откат на обычное поведение). Проверить в Task 15 Step 3: если хук отваливается раньше 30 мин — уменьшить `approval.timeout_seconds` до наблюдаемого потолка и переустановить хуки (`manage.py install-hooks`).
