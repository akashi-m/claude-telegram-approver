import os
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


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


def _state():
    return {"offset": 0, "last_activity": 0.0}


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

    def test_stale_pid_is_taken_over(self):
        import daemon
        from ta import paths
        paths.ensure_dirs()
        paths.pid_path().write_text(str(2**31 - 1))  # no such process → stale
        self.assertTrue(daemon.acquire_singleton())
        daemon.release_singleton()

    def test_release_only_removes_own(self):
        import daemon
        from ta import paths
        paths.ensure_dirs()
        paths.pid_path().write_text(str(2**31 - 1))  # a different (foreign) pid
        daemon.release_singleton()
        self.assertTrue(paths.pid_path().exists())

    def test_owner_callback_writes_response(self):
        import daemon
        from ta import ipc
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "callback", "chat_id": 55, "data": "approve:R1", "callback_id": "c"}
        daemon.route_update(norm, FakeClient(), cfg, _state())
        self.assertEqual(ipc.wait_for_response("R1", 1.0), {"decision": "approve"})

    def test_non_owner_ignored(self):
        import daemon
        from ta import ipc
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "callback", "chat_id": 999, "data": "approve:R2", "callback_id": "c"}
        daemon.route_update(norm, FakeClient(), cfg, _state())
        self.assertIsNone(ipc.wait_for_response("R2", 0.3))

    def test_path_traversal_rid_rejected(self):
        import daemon
        from ta import paths
        paths.ensure_dirs()
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "callback", "chat_id": 55, "data": "approve:../evil", "callback_id": "c"}
        daemon.route_update(norm, FakeClient(), cfg, _state())
        # No traversal: nothing written one level up from responses/ ...
        self.assertFalse((paths.runtime_dir() / "evil.json").exists())
        # ... and no response file written inside responses/ either.
        self.assertEqual(list(paths.responses_dir().glob("*")), [])

    def test_process_approval_sends_buttons(self):
        import daemon
        fc = FakeClient()
        daemon.process_request(
            {"id": "R3", "type": "approval", "payload": {"text": "⚠️ act"}}, fc, {"owner_chat_id": 55})
        self.assertEqual(len(fc.sent), 1)
        self.assertIsNotNone(fc.sent[0]["buttons"])

    def test_stop_command_returns_sentinel(self):
        import daemon
        fc = FakeClient()
        cfg = {"owner_chat_id": 55}
        norm = {"kind": "command", "chat_id": 55, "text": "/stop"}
        self.assertEqual(daemon.route_update(norm, fc, cfg, _state()), "stop")
        self.assertEqual(len(fc.sent), 1)

    def test_offset_persists(self):
        import daemon
        daemon._save_offset(42)
        self.assertEqual(daemon._load_offset(), 42)

    def test_is_conflict(self):
        import daemon
        err = urllib.error.HTTPError("http://x", 409, "Conflict", {}, None)
        self.assertTrue(daemon._is_conflict(err))
        err500 = urllib.error.HTTPError("http://x", 500, "Server Error", {}, None)
        self.assertFalse(daemon._is_conflict(err500))
        self.assertFalse(daemon._is_conflict(ValueError("nope")))


if __name__ == "__main__":
    unittest.main()
