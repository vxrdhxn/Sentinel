import pytest

from backend.app.database import check_database_connection

pytestmark = pytest.mark.usefixtures("postgres_database")


def test_database_connection():
    assert check_database_connection() is True
