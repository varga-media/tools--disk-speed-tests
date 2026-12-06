"""Regression tests for JSONFormatter handling of non-dict extra_fields."""

import json
import logging
import sys
import unittest
from unittest.mock import MagicMock, patch


def _make_record(extra_fields=None, set_extra=False):
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname="/test/file.py",
        lineno=42,
        msg="Test message",
        args=(),
        exc_info=None,
    )
    record.module = "test_module"
    record.funcName = "test_function"
    record.created = 1640995200.0
    if set_extra:
        record.extra_fields = extra_fields
    return record


class TestJSONFormatterExtraFields(unittest.TestCase):
    """Ensure JSONFormatter.format safely handles invalid and valid extra_fields."""

    def _get_formatter(self):
        from diskbench.core.monitoring import JSONFormatter

        return JSONFormatter()

    def test_extra_fields_none_does_not_crash(self):
        with patch.dict(sys.modules, {"psutil": MagicMock()}):
            formatter = self._get_formatter()
            record = _make_record(extra_fields=None, set_extra=True)
            data = json.loads(formatter.format(record))

        self.assertEqual(data["level"], "INFO")
        self.assertEqual(data["message"], "Test message")
        self.assertNotIn("extra_fields", data)

    def test_extra_fields_non_dict_does_not_crash(self):
        for bad_value in ("not-a-dict", 123, ["a"]):
            with self.subTest(bad_value=bad_value):
                with patch.dict(sys.modules, {"psutil": MagicMock()}):
                    formatter = self._get_formatter()
                    record = _make_record(extra_fields=bad_value, set_extra=True)
                    data = json.loads(formatter.format(record))

                self.assertEqual(data["level"], "INFO")
                self.assertEqual(data["message"], "Test message")

    def test_extra_fields_valid_dict_preserved_and_timestamp_mapped(self):
        with patch.dict(sys.modules, {"psutil": MagicMock()}):
            formatter = self._get_formatter()
            record = _make_record(
                extra_fields={"test_id": "test-123", "timestamp": 1640995200.5},
                set_extra=True,
            )
            data = json.loads(formatter.format(record))

        self.assertEqual(data["test_id"], "test-123")
        self.assertEqual(data["event_ts"], 1640995200.5)
        self.assertNotIn("timestamp", data)


if __name__ == "__main__":
    unittest.main()
