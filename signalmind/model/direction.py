"""Compass approaches of an intersection, as used by the DSL (``queue(NORTH)``)."""

from __future__ import annotations

from enum import Enum


class Direction(Enum):
    """One approach of an intersection; ``value`` is its index in per-direction tuples.

    The order is NORTH, EAST, SOUTH, WEST (clockwise), so ``record.queue_by_direction[d.value]``
    is the queue on approach ``d``.
    """

    NORTH = 0
    EAST = 1
    SOUTH = 2
    WEST = 3
