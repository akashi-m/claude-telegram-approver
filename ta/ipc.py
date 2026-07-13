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
