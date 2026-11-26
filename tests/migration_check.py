"""Run real migration commands against a separate SQLite database."""

import sys
from pathlib import Path

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from tests.test_environment import assert_installed_package

assert_installed_package()

scratch = Path(sys.argv[1])
migrations = scratch / "generated_migrations"
migrations.mkdir()
(migrations / "__init__.py").write_text("")
sys.path.insert(0, str(scratch))
settings.configure(
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": str(scratch / "migration.sqlite3")}},
    INSTALLED_APPS=["tests.testapp"],
    MIGRATION_MODULES={"testapp": "generated_migrations"},
    DEFAULT_AUTO_FIELD="django.db.models.AutoField",
    SECRET_KEY="migration-test-only",
)
django.setup()

from tests.testapp.fields import Person  # noqa: E402

call_command("makemigrations", "testapp", verbosity=1)
assert (migrations / "0001_initial.py").is_file()
call_command("migrate", verbosity=1)
executor = MigrationExecutor(connection)
state = executor.loader.project_state()
record_model = state.apps.get_model("testapp", "Record")
field = record_model._meta.get_field("person")
assert field.max_length == 73
assert field.null and field.blank
assert field.verbose_name == "Primary person"
assert record_model._meta.get_field("person_fname").max_length == 73
assert record_model._meta.get_field("alternate_fname").max_length == 41
assert not field.concrete
names = [field.name for field in record_model._meta.local_fields]
assert len(names) == len(set(names)) == 8, names
with connection.cursor() as cursor:
    columns = connection.introspection.get_table_description(cursor, record_model._meta.db_table)
assert {column.name for column in columns} == {
    "id", "person_fname", "person_age", "alternate_fname", "alternate_age", "label"
}
record = record_model.objects.create(person=Person("Ada", 36), alternate=Person("Lin", 24))
assert record_model.objects.get(pk=record.pk).person == Person("Ada", 36)
for name in ("DerivedRecord", "OtherDerivedRecord", "ChildRecord"):
    model = state.apps.get_model("testapp", name)
    row = model.objects.create(person=Person("Ada", 36))
    assert model.objects.get(pk=row.pk).person == Person("Ada", 36)
call_command("makemigrations", "testapp", check=True, dry_run=True, verbosity=1)
call_command("migrate", "testapp", "zero", verbosity=1)
assert record_model._meta.db_table not in connection.introspection.table_names()
call_command("migrate", verbosity=1)
print("PASS: migration creation, apply, historical reconstruction, no drift, reverse, reapply")
