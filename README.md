# django-typed-fields

Django fields for typed values and compound values stored in scalar columns.
Use domain types in Django models and store compound values in ordinary database columns.
The package depends on Django and attrs.

## Install

```sh
python -m pip install django-typed-fields
```

Requires Python 3.12 or newer and Django 5.2, 6.0, or 6.1.
See the current test profiles below.

## Typed values

Compose `TypedField` with a concrete Django field. Provide `TYPE` and any required storage conversion.
Place field subclasses in an importable module so migrations can import them.

```python
from django import forms
from django.db import models
from django_typed_fields import TypedField


class Label(str):
    def __new__(cls, value):
        if not value or not value.isascii():
            raise ValueError("Label must contain nonempty ASCII text.")
        return super().__new__(cls, value)


class LabelField(TypedField, models.CharField):
    TYPE = Label
    FORM_FIELD = forms.CharField

    def get_prep_value(self, value):
        value = self.to_python(value)
        return None if value is None else str(value)
```

`to_python()` preserves typed instances. For nullable fields, untyped empty values become `None`.
`from_db_value()` preserves database `NULL`. Other values pass through `parse_type()`.
The default parser converts `ValueError` into Django `ValidationError`, with code `invalid`, the input value, and the original cause.
`TypeError` and other programming errors propagate. Override `parse_type()` when the domain needs a different conversion.
`validate_type()` uses the same parser. `FORM_FIELD` selects the form class when provided.
Model attribute assignment does not automatically convert or validate typed values. Use `full_clean()` for model validation.

## Compound values

A compound field has no column. Its components create columns named `{field_name}_{component_name}`.
Use a concrete, importable subclass. Each instance must create fresh component definitions.
This example belongs in an application's model or field module:

```python
from dataclasses import dataclass

from django.db import models
from django_typed_fields import CompoundField


@dataclass
class Person:
    fname: str
    age: int


class PersonField(CompoundField):
    KLASS = Person

    def __init__(self, verbose_name=None, name=None, *, name_length=40, **kwargs):
        self.name_length = name_length
        options = {key: kwargs[key] for key in ("null", "blank") if key in kwargs}
        super().__init__(
            verbose_name,
            name,
            subfields=[
                self.subfield_factory("fname", models.CharField(max_length=name_length, **options)),
                self.subfield_factory("age", models.IntegerField(**options)),
            ],
            **kwargs,
        )

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["name_length"] = self.name_length
        return name, path, args, kwargs


class Contact(models.Model):
    person = PersonField(name_length=80, null=True, blank=True)
    label = LabelField(max_length=40, null=True, blank=True)


contact = Contact(person=Person("Ada", 36))
assert contact.person_age == 36
contact.person_age = 37
assert contact.person == Person("Ada", 37)
contact.person = None
assert contact.person_fname is None
assert contact.person_age is None
```

Run normal Django migrations to create the component columns.
Each subclass must preserve its configuration in `deconstruct()`, including nondefault options.
Keep custom field classes importable while existing migrations reference them.
The package tests migration creation, application, historical models, reversal, and repeated application with SQLite.

Every compound read creates a detached object from current component attributes. Mutating that object does not change the model.
Assign the changed object back to the compound attribute to update the model's components.
The default `repack()` returns `None` if any component is `None`. Zero and empty strings remain valid component values.
Assigning `None` clears every component. Each component's `null` setting controls database acceptance.
Compound `null` and `blank` options do not automatically configure components. The subclass must pass those options explicitly.

Default packing requires component names to match constructor arguments. Constructor errors propagate from `repack()`.
Missing or extra components raise `SubfieldsMissingError` or `SubfieldsExceedingError`, both Django `ImproperlyConfigured` subclasses.
Override both `repack()` and `unpack()` to use a custom mapping without automatic alignment checks.
`unpack()` must return a dictionary with the compound name and component attribute names.
Invalid assignment can raise `AttributeError` when the value lacks a required component.

## Queries and public API

The public exports are `TypedField`, `CompoundField`, `SubfieldsMissingError`, and `SubfieldsExceedingError`.
Descriptor classes and component records are implementation details. Use `self.subfield_factory()` to define components.

Use concrete scalar fields as components and named constructor arguments for default packing.
For other constructor signatures, override `repack()` and `unpack()`.
Use component names for filters, query updates, `values()`, and `save(update_fields=...)`.
Build forms and serializers from the component fields.

## Supported versions

The test matrix uses two stack profiles:

| Profile | Python | Django |
| --- | --- | --- |
| latest | 3.15.2 | 6.1.3 |
| lts | 3.14.10 | 5.2.19 (LTS) |

Only Django has an LTS designation. Python has no equivalent LTS line.
Package metadata still permits Python 3.12 or newer and Django 5.2, 6.0, or 6.1.

Every environment tests an installed wheel with SQLite, without finance-types or Django REST framework.
The suite executes the README examples and checks migrations, including historical models, drift, reversal, and reapplication.

## Tests and contributions

Install the two Python versions above and tox 4.53.0 in a virtual environment.
Make the interpreters available on `PATH`, then run:

```sh
tox run
```

Tox builds a wheel and runs every environment in `tox.ini`. Missing interpreters fail the run.
Temporary files, test databases, caches, and environments stay under the system temporary directory.
Set `TOX_WORK_DIR` to choose a different external working directory.
GitHub Actions runs exactly two compatibility jobs, one per profile. Each job builds and tests an installed wheel.
Release tests install the prebuilt release wheel without rebuilding it.

For a bug report, include your Python and Django versions and a small reproducer.
For a contribution, add a test for the behavior and run the matrix before submitting a pull request.
Keep field subclasses importable and preserve their migration configuration when changing field behavior.

## Maintainer releases

1. Update the static version in `pyproject.toml` and the version assertions in the tests.
2. Create a stable tag named `v{project.version}` and publish its GitHub release.
3. The release workflow resolves the tag to one commit and checks the version.
4. It builds the wheel and sdist once, then tests that wheel across the full matrix.
5. After the tests and environment approval, the publishing job uploads those same distributions.

Before enabling publication, register a PyPI Trusted Publisher for `release.yml` and its GitHub environment.
Configure that environment with required reviewers and set the repository variable `PYPI_ENVIRONMENT` to its name.
Set `PYPI_PUBLISH_ENABLED=true` to enable the publishing job.
Publish django-typed-fields before any finance-types release that depends on it.

## License

MIT. Copyright 2026 Henrique Bastos.

## Thank you to Routable

[Routable](https://routable.com) sponsored the development of this library.
Working at [Routable](https://routable.com) is an awesome experience, with a developer-first culture that fosters innovation and growth.
If you're interested in joining a dynamic team, [check out our job opportunities here](https://routable.com/careers/)!

## Authors

- Henrique Bastos <henrique@bastos.net>
