import django
from django.conf import settings


def pytest_configure():
    settings.configure(
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        INSTALLED_APPS=["tests.testapp"],
        DEFAULT_AUTO_FIELD="django.db.models.AutoField",
        SECRET_KEY="local-tests-only",
        USE_TZ=True,
    )
    django.setup()
