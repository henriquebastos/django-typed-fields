from importlib.metadata import distribution, version
from importlib.util import find_spec
import json
import os
from pathlib import Path
import platform
import sys

import django_typed_fields


def assert_installed_package():
    package_file = Path(django_typed_fields.__file__).resolve()
    installed_file = Path(
        distribution("django-typed-fields").locate_file("django_typed_fields/__init__.py")
    ).resolve()
    project = Path(__file__).resolve().parents[1]
    assert package_file == installed_file, (package_file, installed_file)
    assert package_file.is_relative_to(Path(sys.prefix).resolve()), package_file
    assert not package_file.is_relative_to(project), package_file


def test_package_imports_from_installed_distribution():
    assert_installed_package()


def test_environment_has_no_finance_or_drf_dependency():
    assert find_spec("finance_types") is None
    assert find_spec("rest_framework") is None


def test_environment_uses_requested_versions():
    if expected := os.environ.get("EXPECTED_PYTHON"):
        assert platform.python_version() == expected
    if expected := os.environ.get("EXPECTED_DJANGO"):
        assert version("Django") == expected


if __name__ == "__main__":
    test_package_imports_from_installed_distribution()
    test_environment_has_no_finance_or_drf_dependency()
    test_environment_uses_requested_versions()
    print(json.dumps({
        "python": platform.python_version(),
        "package_location": str(Path(django_typed_fields.__file__).resolve()),
        "distributions": {
            name: version(name)
            for name in ("django-typed-fields", "Django", "attrs", "pytest", "pytest-django")
        },
    }, indent=2))
