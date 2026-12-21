"""Command-line entry point (placeholder until feature/runtime-concurrency)."""

from __future__ import annotations

import sys
from collections.abc import Sequence

_NOT_READY = (
    "signalmind: the CLI is not implemented yet "
    "(planned: python -m signalmind policies/city.tp [--seconds N] [--seed S] "
    "[--controller fixed|maxpressure|mplight] [--gui])."
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the SignalMind command-line program.

    Requires: the interpreter is not running with ``-O``.
    Effects:  prints a not-implemented message to stderr and returns a
              non-zero exit code. If ``-O`` is active, prints an error
              instead, because ``-O`` disables the ``_check_rep`` assertions.

    Args:
        argv: command-line arguments without the program name; None means
            ``sys.argv[1:]``.
    Returns:
        The process exit code (2 under ``-O``, 1 otherwise).
    """
    if not __debug__:
        print("signalmind: do not run with python -O (it disables _check_rep).", file=sys.stderr)
        return 2
    _ = sys.argv[1:] if argv is None else list(argv)
    print(_NOT_READY, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
