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
