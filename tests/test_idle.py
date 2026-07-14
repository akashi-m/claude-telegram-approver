import unittest
from unittest import mock


class TestIdleParse(unittest.TestCase):
    def test_parses_nanoseconds_to_seconds(self):
        from ta.idle import parse_hid_idle
        sample = '    | |   "HIDIdleTime" = 5000000000\n    | |   "x" = 1\n'
        self.assertAlmostEqual(parse_hid_idle(sample), 5.0, places=3)

    def test_absent_returns_negative(self):
        from ta.idle import parse_hid_idle
        self.assertEqual(parse_hid_idle("nothing here"), -1.0)


class TestIdleSeconds(unittest.TestCase):
    def test_failsafe_returns_zero_on_error(self):
        from ta import idle
        with mock.patch.object(idle.subprocess, "run", side_effect=OSError("boom")):
            self.assertEqual(idle.idle_seconds(), 0.0)


if __name__ == "__main__":
    unittest.main()
