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
