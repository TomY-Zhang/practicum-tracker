import pytest

from webapp.lib.manager import DatabaseManager


class TestDatabaseManager:
    @pytest.fixture(scope="class")
    @classmethod
    def manager(self):
        yield DatabaseManager(":memory:")

    def test_save_edited(self, manager):
        assert isinstance(manager, DatabaseManager)
