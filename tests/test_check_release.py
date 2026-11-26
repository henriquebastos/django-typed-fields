from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("tag", ["v0.0.0", "0.1.0", "v0.1.0rc1"])
def test_check_release_rejects_mismatched_or_prerelease_tags(tag):
    script = Path(__file__).resolve().parents[1] / "scripts/check_release.py"
    result = subprocess.run([sys.executable, str(script), tag], capture_output=True, text=True)
    assert result.returncode != 0
    assert "Release tag must be v0.1.0" in result.stderr


def test_check_release_accepts_project_version_tag():
    script = Path(__file__).resolve().parents[1] / "scripts/check_release.py"
    result = subprocess.run([sys.executable, str(script), "v0.1.0"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "Release tag matches project version: v0.1.0" in result.stdout
