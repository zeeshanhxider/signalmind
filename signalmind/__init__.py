"""SignalMind: event-triggered traffic agents on SUMO.

Operators write trigger policies in a small DSL; when an event from the
simulator matches a trigger, the named agent wakes up, does one job and
exits. Two agents: PressureAgent (MPLight, AAAI 2020) and EmvAgent
(EMVLight routing, AAAI 2022).

Never run with ``python -O``: it strips ``assert`` and so disables the
``_check_rep`` invariant checks.
"""

__version__ = "0.1.0"
