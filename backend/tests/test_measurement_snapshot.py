import unittest
from types import SimpleNamespace

from app.models.measurement import Measurement
from app.routers.measurement import snapshot_profile


class ProfileSnapshotTests(unittest.TestCase):
    def test_snapshot_copies_current_profile_values(self):
        user = SimpleNamespace(weight=60.5, age=25, gender="female")
        self.assertEqual(
            snapshot_profile(user),
            {"weight": 60.5, "age": 25, "gender": "female"},
        )

    def test_snapshot_keeps_missing_values_empty(self):
        user = SimpleNamespace(weight=None, age=None, gender=None)
        self.assertEqual(
            snapshot_profile(user),
            {"weight": None, "age": None, "gender": None},
        )

    def test_snapshot_is_independent_of_later_profile_changes(self):
        user = SimpleNamespace(weight=60.5, age=25, gender="female")
        snapshot = snapshot_profile(user)
        user.weight = 70
        self.assertEqual(snapshot["weight"], 60.5)

    def test_measurement_table_has_snapshot_columns(self):
        columns = Measurement.__table__.columns.keys()
        for name in ("weight", "age", "gender"):
            self.assertIn(name, columns)


if __name__ == "__main__":
    unittest.main()
