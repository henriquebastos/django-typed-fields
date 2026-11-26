"""Require a stable release tag that matches the project's static version."""

from pathlib import Path
import re
import sys
import tomllib


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/check_release.py vVERSION")

    project = Path(__file__).resolve().parents[1]
    metadata = tomllib.loads((project / "pyproject.toml").read_text())
    version = metadata["project"]["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise SystemExit(f"Release version must be stable: {version}")
    expected_tag = f"v{version}"
    if sys.argv[1] != expected_tag:
        raise SystemExit(f"Release tag must be {expected_tag}, got {sys.argv[1]}")
    print(f"Release tag matches project version: {expected_tag}")


if __name__ == "__main__":
    main()
