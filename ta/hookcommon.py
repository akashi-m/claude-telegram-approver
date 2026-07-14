import contextlib
import fcntl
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
        return None  # true no-op: respect the user's normal terminal flow

    is_question = tool_name == "AskUserQuestion"
    if not is_question and not describe.is_gated(tool_name, tool_input):
        return None  # ungated/safe action: don't interfere

    cfg = cfgmod.load_config()
    threshold = cfg["auto_mode"]["idle_threshold_seconds"]
    target = decide_target(mode, idle.idle_seconds(), threshold)
    if target != "telegram":
        return None  # auto-mode at the desk → normal terminal behavior

    if not cfgmod.is_ready(cfg):
        # We meant to gate (away-mode, gated action) but can't reach Telegram →
        # force a prompt so nothing auto-runs via the allowlist.
        return pre_ask()

    ensure_daemon()
    timeout = cfg["approval"]["timeout_seconds"]

    if is_question:
        questions = tool_input.get("questions", [])
        if len(questions) != 1:
            return pre_ask()  # multi-question v1 fallback → defer to terminal
        text, options = _question_payload(tool_input)
        if not options:
            return pre_ask()
        rid = ipc.write_request("question", {"text": text, "options": options})
        resp = ipc.wait_for_response(rid, timeout)
        if resp is None:
            return pre_ask()
        idx = resp.get("index", 0)
        if not (0 <= idx < len(options)):
            return pre_ask()  # bad index → never decide automatically
        chosen = options[idx]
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
                if not isinstance(rec, dict):
                    continue
                if rec.get("type") == "assistant":
                    msg = rec.get("message")
                    if not isinstance(msg, dict):
                        continue  # tolerate {"message": null} and other odd rows
                    content = msg.get("content")
                    if not isinstance(content, list):
                        continue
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
        if cfg["detail_level"] == "abstract":
            text = "✅ Готово."
        else:
            text = "✅ Готово. " + _last_assistant_summary(data.get("transcript_path"))
        ipc.write_request("notify", {"text": text})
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


@contextlib.contextmanager
def _state_lock():
    # Serialize the state.json read-modify-write across concurrent hooks
    # (e.g. two SessionStart hooks firing at once). POSIX-only, consistent
    # with idle.py's macOS assumption.
    paths.ensure_dirs()
    lockf = open(paths.state_path().parent / "state.lock", "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(lockf, fcntl.LOCK_UN)
        lockf.close()


def run_session(data: dict, event: str):
    if modes.get_mode() == "off":
        return None
    cfg = cfgmod.load_config()
    if not cfgmod.is_ready(cfg):
        return None
    sid = data.get("session_id", "unknown")
    if event == "start":
        ensure_daemon()
        with _state_lock():
            st = _load_state()
            st.setdefault("sessions", {})[sid] = data.get("cwd", "")
            _save_state(st)
        if cfg["notifications"].get("on_session_start", False):
            ipc.write_request("notify", {"text": "🟢 Сессия Claude началась"})
    elif event == "end":
        with _state_lock():
            st = _load_state()
            st.get("sessions", {}).pop(sid, None)
            _save_state(st)
    return None
