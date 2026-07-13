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
