import pytest
from pandas import DataFrame

from webapp.lib.manager import DatabaseManager, validate_log_hours


class TestDatabaseManager:
    @pytest.fixture(scope="class")
    @classmethod
    def manager(self):
        yield DatabaseManager(":memory:")

    def test_validate_log_hours(self):
        changes = {
            "id": 1,
            "hours_a1": 5,
        }
        df_row = {
            "id": 1,
            "hours_a": 0,
            "hours_a1": 2,
            "hours_b": 6,
            "hours_b1": 5,
            "hours_b2": 1,
        }
        df = DataFrame([df_row])

        new_row = validate_log_hours(changes, df, 0)
        assert new_row["hours_a"] == 5
        assert "hours_b" not in new_row
