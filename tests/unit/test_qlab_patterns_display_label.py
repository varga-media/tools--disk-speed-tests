"""Regression tests for QLabTestPatterns.get_test_display_label."""

import pytest

from diskbench.core.qlab_patterns import QLabTestPatterns, TestId


def test_get_test_display_label_rejects_none():
    patterns = QLabTestPatterns()
    with pytest.raises(ValueError, match="Invalid TestId"):
        patterns.get_test_display_label(None)


def test_get_test_display_label_rejects_non_testid_type():
    patterns = QLabTestPatterns()
    with pytest.raises(ValueError, match="Invalid TestId"):
        patterns.get_test_display_label(123)


def test_get_test_display_label_rejects_invalid_string():
    patterns = QLabTestPatterns()
    with pytest.raises(ValueError, match="Invalid TestId"):
        patterns.get_test_display_label("unknown_test_id")


def test_get_test_display_label_valid_enum_and_string():
    patterns = QLabTestPatterns()
    assert patterns.get_test_display_label(TestId.QUICK_MAX_MIX) == "Test 1"
    assert patterns.get_test_display_label("prores_422_real") == "Test 3"
    assert patterns.get_test_display_label(TestId.THERMAL_MAXIMUM) == "Test 2"
