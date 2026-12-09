import pytest
from django.test import override_settings


@pytest.fixture(autouse=True, scope="session")
def test_settings(django_test_environment):
    with override_settings(
        PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
        STORAGES={
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
            }
        },
    ):
        yield
