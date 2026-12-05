"""Hardening tests for diskbench/core/retry_logic.py.

Covers:
- Parameter validation (negative/bool max_retries, negative/NaN/Inf delays and multipliers)
  for exponential_backoff(), with_retry(), and RetryableOperation
- Explicit empty retriable_exceptions=() must retry nothing (not fall back to (Exception,))
- Rejecting non-exception-type entries in retriable_exceptions
- Preventing OverflowError in exponential_backoff() when backoff_multiplier ** attempt overflows
- Honoring permanent-failure detection (should_retry) inside RetryableOperation.__exit__
"""

import pytest

from diskbench.core import retry_logic


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_retries": -1},
        {"max_retries": True},
        {"initial_delay": -0.5},
        {"initial_delay": float("nan")},
        {"initial_delay": float("inf")},
        {"max_delay": -1.0},
        {"max_delay": float("nan")},
        {"backoff_multiplier": 0.0},
        {"backoff_multiplier": -2.0},
        {"backoff_multiplier": float("inf")},
    ],
)
def test_exponential_backoff_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        @retry_logic.exponential_backoff(**kwargs)
        def fn():
            return "ok"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_retries": -1},
        {"max_retries": True},
        {"delay": -1.0},
        {"delay": float("nan")},
        {"delay": float("inf")},
        {"retriable_exceptions": (int,)},
        {"retriable_exceptions": ValueError},
    ],
)
def test_with_retry_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        @retry_logic.with_retry(**kwargs)
        def fn():
            return "ok"


def test_with_retry_empty_retriable_exceptions_retries_nothing(monkeypatch):
    sleep_calls = []
    monkeypatch.setattr(retry_logic.time, "sleep", sleep_calls.append)
    attempts = 0

    @retry_logic.with_retry(max_retries=3, delay=0.1, retriable_exceptions=())
    def fail_once():
        nonlocal attempts
        attempts += 1
        raise ValueError("do not retry")

    with pytest.raises(ValueError, match="do not retry"):
        fail_once()
    assert attempts == 1
    assert sleep_calls == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_retries": -1},
        {"max_retries": False},
        {"initial_delay": -0.1},
        {"initial_delay": float("nan")},
        {"initial_delay": float("inf")},
        {"retriable_exceptions": (str,)},
    ],
)
def test_retryable_operation_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        retry_logic.RetryableOperation("op", **kwargs)


def test_retryable_operation_empty_retriable_exceptions_retries_nothing(monkeypatch):
    sleep_calls = []
    monkeypatch.setattr(retry_logic.time, "sleep", sleep_calls.append)
    op = retry_logic.RetryableOperation("op", max_retries=3, initial_delay=0.1, retriable_exceptions=())

    with pytest.raises(ValueError, match="no retry"):
        with op:
            raise ValueError("no retry")
    assert sleep_calls == []


def test_retryable_operation_exit_does_not_suppress_permanent_failure(monkeypatch):
    sleep_calls = []
    monkeypatch.setattr(retry_logic.time, "sleep", sleep_calls.append)
    op = retry_logic.RetryableOperation("write", max_retries=3, initial_delay=0.1, retriable_exceptions=(RuntimeError,))

    with pytest.raises(RuntimeError, match="Permission denied"):
        with op:
            raise RuntimeError("Permission denied")
    assert sleep_calls == []


def test_exponential_backoff_clamps_overflowing_delay_to_max_delay(monkeypatch):
    sleep_calls = []
    monkeypatch.setattr(retry_logic.time, "sleep", sleep_calls.append)

    @retry_logic.exponential_backoff(
        max_retries=320,
        initial_delay=1.0,
        max_delay=5.0,
        backoff_multiplier=10.0,
        jitter=False,
    )
    def always_fail():
        raise RuntimeError("transient")

    with pytest.raises(RuntimeError, match="transient"):
        always_fail()
    assert len(sleep_calls) == 320
    assert all(0.0 <= d <= 5.0 for d in sleep_calls)
    assert sleep_calls[-1] == 5.0
