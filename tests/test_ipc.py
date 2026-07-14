import os
import tempfile
import unittest
from unittest import mock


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

    def test_request_file_is_chmod_600(self):
        from ta import ipc, paths
        ipc.write_request("approval", {"text": "secret command"})
        files = list(paths.requests_dir().glob("*.json"))
        self.assertEqual(len(files), 1)
        mode = oct(os.stat(files[0]).st_mode & 0o777)
        self.assertEqual(mode, "0o600")

    def test_inbox_survives_same_timestamp(self):
        from ta import ipc
        # Same microsecond for both pushes: without a unique suffix the second
        # file overwrites the first and a message is silently dropped.
        with mock.patch.object(ipc.time, "time", return_value=123.456789), \
                mock.patch.object(ipc, "new_id", side_effect=["aaa", "bbb"]):
            ipc.push_inbox("first")
            ipc.push_inbox("second")
        self.assertEqual(ipc.pop_inbox(), "first")
        self.assertEqual(ipc.pop_inbox(), "second")
        self.assertIsNone(ipc.pop_inbox())

    def test_claim_requests_sorted_by_created(self):
        from ta import ipc
        # Filenames (new_id) sort OPPOSITE to creation order; claim must still
        # return records chronologically by their "created" timestamp.
        with mock.patch.object(ipc, "new_id", side_effect=["zzz", "aaa"]), \
                mock.patch.object(ipc.time, "time", side_effect=[100.0, 200.0]):
            ipc.write_request("approval", {"n": 1})  # created=100, file zzz
            ipc.write_request("approval", {"n": 2})  # created=200, file aaa
        recs = ipc.claim_requests()
        self.assertEqual([r["payload"]["n"] for r in recs], [1, 2])


if __name__ == "__main__":
    unittest.main()
