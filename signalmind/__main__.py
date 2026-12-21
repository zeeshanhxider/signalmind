"""Allow ``python -m signalmind``; delegates to :mod:`signalmind.app.__main__`."""

from signalmind.app.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
