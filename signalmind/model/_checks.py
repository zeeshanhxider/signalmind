"""Validation and defensive-copying helpers shared by the model types (private).

Every helper names the offending field in its error message, so a failed
``__post_init__`` says exactly which argument was wrong.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any


def text(name: str, value: Any) -> str:
    """Return value if it is a string with non-blank content, else raise ValueError."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string, got {value!r}")
    return value


def optional_text(name: str, value: Any) -> str | None:
    """Return None or a non-blank string; an empty string is rejected."""
    return None if value is None else text(name, value)


def finite_non_negative(name: str, value: Any) -> float:
    """Return value as a float if it is a finite number >= 0, else raise."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and >= 0, got {value!r}")
    return float(value)


def non_negative_int(name: str, value: Any) -> int:
    """Return value if it is an int (not bool) >= 0, else raise."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")
    return value


def _sequence(name: str, values: Any) -> Sequence[Any]:
    if isinstance(values, str | bytes) or not isinstance(values, Sequence):
        raise TypeError(f"{name} must be a list or tuple, got {type(values).__name__}")
    return values


def _length(name: str, items: tuple[Any, ...], length: int | None) -> None:
    if length is not None and len(items) != length:
        raise ValueError(f"{name} must have exactly {length} entries, got {len(items)}")


def int_tuple(
    name: str, values: Any, *, length: int | None = None, non_negative: bool = False
) -> tuple[int, ...]:
    """Copy a sequence of ints (bool rejected) into a new tuple, checking length and sign."""
    items = tuple(_sequence(name, values))
    for v in items:
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError(f"{name} entries must be ints, got {v!r}")
        if non_negative and v < 0:
            raise ValueError(f"{name} entries must be >= 0, got {v}")
    _length(name, items, length)
    return items


def float_tuple(
    name: str,
    values: Any,
    *,
    length: int | None = None,
    non_negative: bool = False,
    non_empty: bool = False,
) -> tuple[float, ...]:
    """Copy a sequence of finite numbers into a new tuple of floats, checking length and sign."""
    items = tuple(_sequence(name, values))
    out: list[float] = []
    for v in items:
        if isinstance(v, bool) or not isinstance(v, int | float):
            raise TypeError(f"{name} entries must be numbers, got {v!r}")
        if not math.isfinite(v):
            raise ValueError(f"{name} entries must be finite, got {v!r}")
        if non_negative and v < 0:
            raise ValueError(f"{name} entries must be >= 0, got {v}")
        out.append(float(v))
    if non_empty and not out:
        raise ValueError(f"{name} must not be empty")
    result = tuple(out)
    _length(name, result, length)
    return result


def text_tuple(name: str, values: Any, *, non_empty: bool = True) -> tuple[str, ...]:
    """Copy a sequence of non-blank strings into a new tuple."""
    items = tuple(_sequence(name, values))
    if non_empty and not items:
        raise ValueError(f"{name} must not be empty")
    for v in items:
        text(f"{name} entry", v)
    return items
