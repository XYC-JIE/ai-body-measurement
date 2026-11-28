"""拍照质量门禁：纯判定逻辑 + 轻量图片检测。

evaluate_quality 不依赖 OpenCV/MediaPipe，便于单元测试；
check_image_bytes 才加载模型，供接口调用。
"""
import threading
from typing import List, Optional

HEAD_Y_MIN = 0.01
FOOT_VISIBILITY_MIN = 0.5
FOOT_Y_MAX = 0.99
BODY_SPAN_MIN = 0.55
SHARPNESS_MIN = 60.0
BRIGHTNESS_MIN = 50.0
BRIGHTNESS_MAX = 230.0
FRONT_RATIO_MIN = 0.55
SIDE_RATIO_MAX = 0.30
LANDMARK_VISIBILITY_MIN = 0.5

CONFIDENCE_HIGH_COUNT = 25
CONFIDENCE_HIGH_VISIBILITY = 0.75
CONFIDENCE_MEDIUM_COUNT = 18
CONFIDENCE_MEDIUM_VISIBILITY = 0.55

MESSAGES = {
    "no_person": "没有检测到人体，请确认照片中有完整的人",
    "head_cropped": "头部超出画面，请把手机拿远一点",
    "foot_cropped": "脚部被裁切，请后退半步或抬高手机",
    "blurry": "照片偏模糊，请保持稳定后重拍",
    "too_dark": "光线偏暗，建议面向光源、避免背光",
    "overexposed": "画面过曝，建议避开强光直射",
    "view_mismatch": "这张照片的视角与所选位置不一致，请确认正/侧面是否放反",
    "low_confidence": "关键点可见度偏低，建议换一张更清晰、无遮挡的照片",
    "subject_too_small": "人物在画面中偏小，靠近一些会更准",
}

_pose = None
_pose_lock = threading.Lock()
_process_lock = threading.Lock()


def _visible(point) -> bool:
    return point["visibility"] >= LANDMARK_VISIBILITY_MIN


def _view_ratio(landmarks) -> Optional[float]:
    needed = (11, 12, 23, 24)
    if not all(_visible(landmarks[i]) for i in needed):
        return None
    shoulder_width = abs(landmarks[11]["x"] - landmarks[12]["x"])
    shoulder_y = (landmarks[11]["y"] + landmarks[12]["y"]) / 2
    hip_y = (landmarks[23]["y"] + landmarks[24]["y"]) / 2
    torso_height = abs(hip_y - shoulder_y)
    if torso_height <= 0.01:
        return None
    return shoulder_width / torso_height


def _detect_view(landmarks) -> str:
    ratio = _view_ratio(landmarks)
    if ratio is None:
        return "unknown"
    if ratio >= FRONT_RATIO_MIN:
        return "front"
    if ratio <= SIDE_RATIO_MAX:
        return "side"
    return "unknown"


def _confidence(landmarks) -> str:
    visible = [p for p in landmarks if _visible(p)]
    if not visible:
        return "low"
    average = sum(p["visibility"] for p in visible) / len(visible)
    if len(visible) >= CONFIDENCE_HIGH_COUNT and average >= CONFIDENCE_HIGH_VISIBILITY:
        return "high"
    if len(visible) >= CONFIDENCE_MEDIUM_COUNT and average >= CONFIDENCE_MEDIUM_VISIBILITY:
        return "medium"
    return "low"


def _full_body_checks(landmarks):
    head_ok = _visible(landmarks[0]) and landmarks[0]["y"] > HEAD_Y_MIN
    # 侧身照常有一侧脚被遮挡，任意一只脚可见即视为脚部入镜
    ankle_ok = any(
        _visible(landmarks[i]) and landmarks[i]["y"] < FOOT_Y_MAX
        for i in (27, 28)
    )
    foot_ok = any(
        _visible(landmarks[i]) and landmarks[i]["y"] < FOOT_Y_MAX
        for i in (31, 32)
    )
    visible_y = [p["y"] for p in landmarks if _visible(p)]
    span = (max(visible_y) - min(visible_y)) if visible_y else 0.0
    return head_ok, ankle_ok and foot_ok, span


def _issue_level(code: str) -> str:
    return "fail" if code in ("no_person", "head_cropped", "foot_cropped", "blurry") else "warn"


def evaluate_quality(
    landmarks: Optional[List[dict]],
    view_hint: Optional[str] = None,
    sharpness: float = 999.0,
    brightness: float = 128.0,
) -> dict:
    """根据关键点与图像指标给出三档质检结果。

    landmarks: 33 个 {"x", "y", "visibility"}；None 表示未检测到人体。
    """
    if not landmarks:
        return {
            "level": "fail",
            "confidence": "low",
            "view": "unknown",
            "view_match": None,
            "checks": {
                "person": {"ok": False, "code": "no_person"},
                "full_body": {"ok": False, "code": "no_person"},
                "sharpness": {"ok": True, "value": sharpness},
                "brightness": {"ok": True, "value": brightness},
            },
            "primary_issue": "no_person",
            "message": MESSAGES["no_person"],
            "action": "retake",
        }

    confidence = _confidence(landmarks)
    view = _detect_view(landmarks)
    view_match = None
    if view_hint in ("front", "side") and view in ("front", "side"):
        view_match = view == view_hint

    head_ok, foot_ok, span = _full_body_checks(landmarks)
    sharpness_ok = sharpness >= SHARPNESS_MIN
    brightness_ok = BRIGHTNESS_MIN <= brightness <= BRIGHTNESS_MAX

    issues = []
    full_body_code = None
    if not head_ok:
        full_body_code = "head_cropped"
        issues.append("head_cropped")
    elif not foot_ok:
        full_body_code = "foot_cropped"
        issues.append("foot_cropped")

    if not sharpness_ok:
        issues.append("blurry")
    if not brightness_ok:
        issues.append("too_dark" if brightness < BRIGHTNESS_MIN else "overexposed")
    if span < BODY_SPAN_MIN:
        issues.append("subject_too_small")
    if view_match is False:
        issues.append("view_mismatch")
    if confidence == "low":
        issues.append("low_confidence")

    fails = [code for code in issues if _issue_level(code) == "fail"]
    warns = [code for code in issues if _issue_level(code) == "warn"]
    if fails:
        level, primary_issue, action = "fail", fails[0], "retake"
    elif warns:
        level, primary_issue, action = "warn", warns[0], "continue"
    else:
        level, primary_issue, action = "pass", None, "none"

    if primary_issue:
        message = MESSAGES[primary_issue]
    else:
        view_label = {"front": "正面视角", "side": "侧面视角"}.get(view, "")
        parts = ["全身在框", view_label, "光线良好"]
        message = " · ".join(part for part in parts if part)

    return {
        "level": level,
        "confidence": confidence,
        "view": view,
        "view_match": view_match,
        "checks": {
            "person": {"ok": True, "code": None},
            "full_body": {"ok": head_ok and foot_ok, "code": full_body_code},
            "sharpness": {"ok": sharpness_ok, "value": round(float(sharpness), 1)},
            "brightness": {"ok": brightness_ok, "value": round(float(brightness), 1)},
        },
        "primary_issue": primary_issue,
        "message": message,
        "action": action,
    }


def resize_for_detection(image, target_width: int = 500):
    import cv2

    height, width = image.shape[:2]
    if width == target_width:
        return image
    target_height = max(1, int(height * target_width / width))
    return cv2.resize(image, (target_width, target_height))


def _load_pose():
    global _pose
    if _pose is not None:
        return _pose
    with _pose_lock:
        if _pose is None:
            import mediapipe as mp

            _pose = mp.solutions.pose.Pose(
                static_image_mode=True,
                model_complexity=1,
                min_detection_confidence=0.5,
            )
    return _pose


def check_image_bytes(data: bytes, view_hint: Optional[str] = None) -> dict:
    import cv2
    import numpy as np

    array = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("无法读取图片")

    # 锐度与亮度在原图上计算，避免上采样把细节抹平
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    brightness = float(hsv[:, :, 2].mean())

    image = resize_for_detection(image)
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    pose = _load_pose()
    with _process_lock:
        result = pose.process(rgb)
    landmarks = None
    if result.pose_landmarks:
        landmarks = [
            {"x": lm.x, "y": lm.y, "visibility": lm.visibility}
            for lm in result.pose_landmarks.landmark
        ]

    return evaluate_quality(
        landmarks,
        view_hint=view_hint,
        sharpness=sharpness,
        brightness=brightness,
    )
