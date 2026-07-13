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
