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
