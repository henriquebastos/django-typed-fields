import configparser
from pathlib import Path
import re
import tomllib

from django.test.utils import isolate_apps

import django_typed_fields


def test_public_exports_are_explicit_and_do_not_expose_descriptor_machinery():
    assert set(django_typed_fields.__all__) == {
        "TypedField", "CompoundField", "SubfieldsMissingError", "SubfieldsExceedingError"
    }
    for private_name in ("CompoundDescriptor", "Subfield", "AutoPackChecker"):
        assert not hasattr(django_typed_fields, private_name)


def test_runtime_dependencies_are_generic():
    project = Path(__file__).resolve().parents[1]
    metadata = tomllib.loads((project / "pyproject.toml").read_text())["project"]
    assert metadata["name"] == "django-typed-fields"
    assert metadata["version"] == "0.1.0"
    assert metadata["requires-python"] == ">=3.12"
    assert metadata["dependencies"] == ["Django>=5.2,<6.2", "attrs>=23.2"]
    assert metadata["license"] == "MIT"


def test_readme_python_examples_execute():
    project = Path(__file__).resolve().parents[1]
    examples = re.findall(r"```python\n(.*?)```", (project / "README.md").read_text(), re.DOTALL)
    assert len(examples) == 2
    namespace = {"__name__": "tests.testapp.documentation"}
    with isolate_apps("tests.testapp"):
        for example in examples:
            exec(compile(example, "README.md", "exec"), namespace)
        field = namespace["Contact"]._meta.get_field("person")
        assert field.deconstruct()[3]["name_length"] == 80
        assert field.subfields[0].instance.max_length == 80


def test_tox_packaging_environment_uses_pep517_build_dependencies():
    project = Path(__file__).resolve().parents[1]
    config = configparser.ConfigParser(interpolation=None)
    config.read(project / "tox.ini")
    assert not config.has_option("testenv:.pkg", "deps")


def test_ci_builds_and_tests_source_without_a_release_artifact():
    project = Path(__file__).resolve().parents[1]
    workflow = (project / ".github/workflows/tests.yml").read_text()
    step = workflow.split("- name: Test source build\n", 1)[1].split("- name:", 1)[0]
    assert "if: ${{ inputs.artifact-name == '' }}" in step
    assert 'run: tox run -e "$TOX_ENV"' in step
    assert "--installpkg" not in step


def test_ci_tests_the_supplied_release_wheel():
    project = Path(__file__).resolve().parents[1]
    workflow = (project / ".github/workflows/tests.yml").read_text()
    step = workflow.split("- name: Test installed wheel\n", 1)[1].split("- name:", 1)[0]
    assert "if: ${{ inputs.artifact-name != '' }}" in step
    assert 'tox run -e "$TOX_ENV" --installpkg "${wheels[0]}"' in step


def test_release_checkout_uses_the_tag_not_a_same_named_branch():
    project = Path(__file__).resolve().parents[1]
    workflow = (project / ".github/workflows/release.yml").read_text()
    resolve = workflow.split("  resolve:\n", 1)[1].split("  build:\n", 1)[0]
    ref = resolve.split("          ref: ", 1)[1].splitlines()[0]
    assert ref == "refs/tags/${{ github.event.release.tag_name }}"


def test_tox_has_only_latest_and_django_lts_profiles():
    project = Path(__file__).resolve().parents[1]
    config = configparser.ConfigParser(interpolation=None)
    config.read(project / "tox.ini")
    assert config["tox"]["env_list"].split() == ["py315-django61", "py314-django52"]
    assert not config["tox"].getboolean("skip_missing_interpreters")
    environment = config["testenv"]
    assert environment["package"] == "wheel"
    assert environment["wheel_build_env"] == ".pkg"
    assert [line.strip() for line in environment["set_env"].splitlines() if ": EXPECTED_" in line] == [
        "py314: EXPECTED_PYTHON = 3.14.10",
        "py315: EXPECTED_PYTHON = 3.15.2",
        "django52: EXPECTED_DJANGO = 5.2.19",
        "django61: EXPECTED_DJANGO = 6.1.3",
    ]
    assert [line.strip() for line in environment["deps"].splitlines() if ":" in line] == [
        "django52: Django==5.2.19",
        "django61: Django==6.1.3",
    ]
    assert "python -m tests.test_environment" in environment["commands"]
    assert "python -m pip check" in environment["commands"]


def test_ci_has_exactly_two_compatibility_jobs_matching_tox():
    project = Path(__file__).resolve().parents[1]
    workflow = (project / ".github/workflows/tests.yml").read_text()
    matrix = workflow.split("      matrix:\n", 1)[1].split("    env:\n", 1)[0]
    assert matrix.splitlines() == [
        "        include:",
        "          - {profile: latest, python: '3.15.2', tox: py315-django61}",
        "          - {profile: lts, python: '3.14.10', tox: py314-django52}",
    ]
    assert "python-version: ${{ matrix.python }}" in workflow
    assert workflow.count("TOX_ENV: ${{ matrix.tox }}") == 2


def test_release_test_calls_require_source_and_artifact_inputs():
    project = Path(__file__).resolve().parents[1]
    workflow = (project / ".github/workflows/tests.yml").read_text()
    inputs = workflow.split("    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
    for name in ("source-sha", "artifact-name"):
        definition = re.split(r"\n      \S", inputs.split(f"      {name}:\n", 1)[1], maxsplit=1)[0]
        assert "type: string" in definition
        assert "required: true" in definition
