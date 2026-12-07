import math
import unittest

from diskbench.core.retry_logic import _validate_delay


class RetryLogicLargeDelayTest(unittest.TestCase):
    def test_unrepresentably_large_integer_delay_is_rejected_as_invalid(self):
        with self.assertRaisesRegex(ValueError, "delay must be a finite number"):
            _validate_delay("delay", 10 ** 1000)

    def test_non_numeric_and_non_finite_values_are_rejected(self):
        for value in (None, "1", math.inf, -math.inf, math.nan):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "delay must be a finite number"):
                    _validate_delay("delay", value)

    def test_sign_constraints_and_representable_values_are_preserved(self):
        self.assertEqual(_validate_delay("delay", 2), 2.0)
        self.assertEqual(_validate_delay("delay", 0), 0.0)
        self.assertEqual(_validate_delay("delay", 2, positive=True), 2.0)
        with self.assertRaisesRegex(ValueError, "delay must be positive"):
            _validate_delay("delay", 0, positive=True)
        with self.assertRaisesRegex(ValueError, "delay must be non-negative"):
            _validate_delay("delay", -1)


if __name__ == "__main__":
    unittest.main()
