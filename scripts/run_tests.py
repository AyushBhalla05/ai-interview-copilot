"""Test suite runner script."""

import sys

import pytest


def main() -> None:
    """Run pytest with passed arguments or defaults."""
    args = sys.argv[1:] if len(sys.argv) > 1 else ["-v", "tests"]
    sys.exit(pytest.main(args))


if __name__ == "__main__":
    main()
