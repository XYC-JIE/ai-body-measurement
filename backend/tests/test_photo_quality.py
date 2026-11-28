import unittest

import numpy as np

from app.services.photo_quality import evaluate_quality, resize_for_detection


REQUIRED = (0, 11, 12, 23, 24, 27, 28, 31, 32)


def make_landmarks():
    lm = [{"x": 0.5, "y": 0.5, "visibility": 0.95} for _ in range(33)]
    lm[0] = {"x": 0.5, "y": 0.06, "visibility": 0.95}    # nose
    lm[11] = {"x": 0.30, "y": 0.25, "visibility": 0.95}  # left shoulder
    lm[12] = {"x": 0.70, "y": 0.25, "visibility": 0.95}  # right shoulder
    lm[23] = {"x": 0.38, "y": 0.55, "visibility": 0.95}  # left hip
    lm[24] = {"x": 0.62, "y": 0.55, "visibility": 0.95}  # right hip
    lm[27] = {"x": 0.42, "y": 0.94, "visibility": 0.95}  # left ankle
    lm[28] = {"x": 0.58, "y": 0.94, "visibility": 0.95}  # right ankle
    lm[31] = {"x": 0.42, "y": 0.96, "visibility": 0.95}  # left foot
    lm[32] = {"x": 0.58, "y": 0.96, "visibility": 0.95}  # right foot
    return lm


class QualityEvaluationTests(unittest.TestCase):
    def test_no_person_is_fail(self):
        result = evaluate_quality(None)
        self.assertEqual(result["level"], "fail")
        self.assertEqual(result["primary_issue"], "no_person")
        self.assertEqual(result["action"], "retake")

    def test_good_front_photo_passes(self):
        result = evaluate_quality(make_landmarks(), view_hint="front", sharpness=200, brightness=120)
        self.assertEqual(result["level"], "pass")
        self.assertEqual(result["confidence"], "high")
        self.assertEqual(result["view"], "front")
        self.assertTrue(result["view_match"])

    def test_cropped_foot_is_fail(self):
        lm = make_landmarks()
        for idx in (27, 28, 31, 32):
            lm[idx]["visibility"] = 0.2
        result = evaluate_quality(lm, view_hint="front", sharpness=200, brightness=120)
        self.assertEqual(result["level"], "fail")
        self.assertEqual(result["primary_issue"], "foot_cropped")

    def test_cropped_head_is_fail(self):
        lm = make_landmarks()
        lm[0]["y"] = 0.005
        result = evaluate_quality(lm, view_hint="front", sharpness=200, brightness=120)
        self.assertEqual(result["level"], "fail")
        self.assertEqual(result["primary_issue"], "head_cropped")

    def test_one_side_of_foot_occluded_is_not_cropped(self):
        lm = make_landmarks()
        for idx in (27, 31):
            lm[idx]["visibility"] = 0.2
        result = evaluate_quality(lm, view_hint="front", sharpness=200, brightness=120)
        self.assertNotEqual(result["primary_issue"], "foot_cropped")

    def test_blurry_is_fail(self):
        result = evaluate_quality(make_landmarks(), view_hint="front", sharpness=10, brightness=120)
        self.assertEqual(result["level"], "fail")
        self.assertEqual(result["primary_issue"], "blurry")

    def test_dark_is_warn(self):
        result = evaluate_quality(make_landmarks(), view_hint="front", sharpness=200, brightness=20)
        self.assertEqual(result["level"], "warn")
        self.assertEqual(result["primary_issue"], "too_dark")
        self.assertEqual(result["action"], "continue")

    def test_side_hint_with_front_photo_warns(self):
        result = evaluate_quality(make_landmarks(), view_hint="side", sharpness=200, brightness=120)
        self.assertEqual(result["level"], "warn")
        self.assertEqual(result["primary_issue"], "view_mismatch")

    def test_low_visibility_warns(self):
        lm = make_landmarks()
        for idx in range(33):
            if idx not in REQUIRED:
                lm[idx]["visibility"] = 0.3
        result = evaluate_quality(lm, view_hint="front", sharpness=200, brightness=120)
        self.assertEqual(result["level"], "warn")
        self.assertEqual(result["confidence"], "low")
        self.assertEqual(result["primary_issue"], "low_confidence")

    def test_foot_crop_wins_over_dark(self):
        lm = make_landmarks()
        for idx in (27, 28, 31, 32):
            lm[idx]["visibility"] = 0.2
        result = evaluate_quality(lm, view_hint="front", sharpness=200, brightness=20)
        self.assertEqual(result["level"], "fail")
        self.assertEqual(result["primary_issue"], "foot_cropped")

    def test_result_always_has_message_and_checks(self):
        result = evaluate_quality(make_landmarks(), view_hint="front", sharpness=200, brightness=120)
        self.assertTrue(result["message"])
        self.assertIn("person", result["checks"])
        self.assertIn("full_body", result["checks"])


class ResizeTests(unittest.TestCase):
    def test_small_image_is_upscaled_to_500(self):
        image = np.zeros((200, 100, 3), dtype=np.uint8)
        self.assertEqual(resize_for_detection(image).shape[1], 500)

    def test_large_image_is_downscaled_to_500(self):
        image = np.zeros((1000, 2000, 3), dtype=np.uint8)
        self.assertEqual(resize_for_detection(image).shape[1], 500)


if __name__ == "__main__":
    unittest.main()
