"""The product computer-control entry. Never dispatch through legacy command parsers."""
from desktop.control.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
