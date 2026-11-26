import os
from pathlib import Path
import subprocess
import sys



def test_real_migrations_preserve_configuration_and_component_columns(tmp_path):
    project = Path(__file__).resolve().parents[1]
    environment = dict(os.environ, PYTHONPATH=str(project), PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(
        [sys.executable, str(project / "tests/migration_check.py"), str(tmp_path)],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS: migration creation, apply, historical reconstruction, no drift, reverse, reapply" in result.stdout
