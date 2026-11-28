import unittest
from types import SimpleNamespace

from app.services.determinism import image_seed
from app.services.ai_model import BodyMeasurementAI


def make_pose_landmarks():
    points = [SimpleNamespace(x=0.5, y=0.5, visibility=0.95) for _ in range(33)]
    points[11] = SimpleNamespace(x=0.30, y=0.25, visibility=0.95)
    points[12] = SimpleNamespace(x=0.70, y=0.25, visibility=0.95)
    points[23] = SimpleNamespace(x=0.38, y=0.55, visibility=0.95)
    points[24] = SimpleNamespace(x=0.62, y=0.55, visibility=0.95)
    return SimpleNamespace(landmark=points)


class ImageSeedTests(unittest.TestCase):
    def test_same_bytes_give_same_seed(self):
        self.assertEqual(image_seed(b"front", b"side"), image_seed(b"front", b"side"))

    def test_different_bytes_give_different_seed(self):
        self.assertNotEqual(image_seed(b"front", b"side"), image_seed(b"front", b"other"))


class MeasurementDeterminismTests(unittest.TestCase):
    def _calculate(self, seed):
        ai = BodyMeasurementAI.__new__(BodyMeasurementAI)
        return ai._calculate_all_measurements(
            make_pose_landmarks(),
            make_pose_landmarks(),
            (500, 800),
            (500, 800),
            200.0,
            seed=seed,
        )

    def test_same_seed_gives_identical_measurements(self):
        self.assertEqual(self._calculate(42), self._calculate(42))

    def test_different_seed_changes_measurements(self):
        self.assertNotEqual(self._calculate(42), self._calculate(43))


if __name__ == "__main__":
    unittest.main()
