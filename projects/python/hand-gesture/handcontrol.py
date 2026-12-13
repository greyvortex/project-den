import math
import time
from pathlib import Path
import urllib.request

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_PATH = Path(__file__).with_name("hand_landmarker.task")

# MediaPipe Hand landmark indices
THUMB_TIP = 4
INDEX_TIP = 8
FINGER_TIPS = [8, 12, 16, 20]
FINGER_PIPS = [6, 10, 14, 18]
FINGER_NAMES = {8: "Index", 12: "Middle", 16: "Ring", 20: "Pinky"}


def ensure_hand_landmarker_model():
    """Download the MediaPipe Tasks model once if it is not already present."""
    if not MODEL_PATH.exists():
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    return str(MODEL_PATH)


def count_extended_fingers(landmarks):
    """Count extended non-thumb fingers using normalized y-coordinates (smaller y = higher)."""
    extended = 0
    for tip_idx, pip_idx in zip(FINGER_TIPS, FINGER_PIPS):
        if landmarks[tip_idx].y < landmarks[pip_idx].y:
            extended += 1
    return extended


def is_open_hand(landmarks):
    """Return True if at least 3 non-thumb fingers are raised."""
    return count_extended_fingers(landmarks) >= 3


def pixel_distance(pt_a, pt_b):
    """Euclidean distance in pixels between two (x, y) points."""
    return math.hypot(float(pt_a[0] - pt_b[0]), float(pt_a[1] - pt_b[1]))


def find_joined_finger(pts, pinch_threshold=35.0):
    """
    Check if the thumb tip (4) is joined with any fingertip (8, 12, 16, 20).
    Returns (tip_index, distance_px) for the closest joined finger, or (None, None).
    """
    thumb_pt = pts[THUMB_TIP]
    best_tip = None
    best_dist = float("inf")

    for tip_idx in FINGER_TIPS:
        dist = pixel_distance(thumb_pt, pts[tip_idx])
        if dist < pinch_threshold and dist < best_dist:
            best_dist = dist
            best_tip = tip_idx

    if best_tip is not None:
        return best_tip, best_dist
    return None, None


def get_cycling_bgr_color(speed=0.25):
    """Generate a smooth shifting rainbow color in BGR format for OpenCV."""
    hue = int((time.time() * speed * 180) % 180)
    hsv_pixel = np.uint8([[[hue, 230, 255]]])
    bgr_pixel = cv2.cvtColor(hsv_pixel, cv2.COLOR_HSV2BGR)[0][0]
    return int(bgr_pixel[0]), int(bgr_pixel[1]), int(bgr_pixel[2])


def build_screen_polygon(hand_a_pts, hand_b_pts):
    """Build a 4-point polygon spanning the space between two hands."""
    if np.mean(hand_a_pts[:, 0]) <= np.mean(hand_b_pts[:, 0]):
        left_hand, right_hand = hand_a_pts, hand_b_pts
    else:
        left_hand, right_hand = hand_b_pts, hand_a_pts

    left_inner_x = int(np.max(left_hand[:, 0]))
    right_inner_x = int(np.min(right_hand[:, 0]))

    if right_inner_x <= left_inner_x + 20:
        return None

    combined_y = np.vstack((left_hand[:, 1], right_hand[:, 1]))
    top_y = int(np.min(combined_y))
    bottom_y = int(np.max(combined_y))

    if bottom_y <= top_y + 20:
        return None

    return np.array(
        [
            [left_inner_x, top_y],
            [right_inner_x, top_y],
            [right_inner_x, bottom_y],
            [left_inner_x, bottom_y],
        ],
        dtype=np.int32,
    )


def draw_volume_ui(frame, volume_pct, active, status_label):
    """Draw a clean visual UI volume meter on the right side of the frame."""
    h, w, _ = frame.shape

    bar_w = 34
    bar_h = int(h * 0.55)
    x1 = w - 75
    y1 = int((h - bar_h) / 2)
    x2 = x1 + bar_w
    y2 = y1 + bar_h

    # Semi-transparent UI card behind meter
    ui_overlay = frame.copy()
    cv2.rectangle(ui_overlay, (x1 - 95, y1 - 35), (x2 + 20, y2 + 45), (20, 20, 20), -1)
    frame[:] = cv2.addWeighted(ui_overlay, 0.55, frame, 0.45, 0)

    # Outer bar frame
    border_color = (0, 255, 180) if active else (130, 130, 130)
    cv2.rectangle(frame, (x1, y1), (x2, y2), border_color, 2)

    # Filled level from bottom up
    clamped = max(0.0, min(100.0, volume_pct))
    fill_h = int((clamped / 100.0) * (bar_h - 4))
    fill_y1 = y2 - 2 - fill_h
    fill_color = (0, 220, 255) if active else (110, 110, 110)
    if fill_h > 0:
        cv2.rectangle(frame, (x1 + 2, fill_y1), (x2 - 2, y2 - 2), fill_color, -1)

    # Percentage & mode text
    cv2.putText(
        frame,
        "UI VOL",
        (x1 - 82, y1 - 10),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (240, 240, 240),
        2,
    )
    cv2.putText(
        frame,
        f"{int(round(clamped))}%",
        (x1 - 82, y2 + 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        border_color,
        2,
    )
    cv2.putText(
        frame,
        status_label,
        (20, h - 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2,
    )


def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam. Check camera permissions or index.")

    model_path = ensure_hand_landmarker_model()
    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=2,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6,
    )

    smooth_volume = 50.0
    pinch_threshold = 35.0  # pixels: adjust if your camera resolution/distance differs

    with vision.HandLandmarker.create_from_options(options) as landmarker:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            results = landmarker.detect(mp_image)

            detected_hands = []
            open_hands_px = []

            if results.hand_landmarks:
                for hand_landmarks in results.hand_landmarks:
                    vision.drawing_utils.draw_landmarks(
                        frame,
                        hand_landmarks,
                        vision.HandLandmarksConnections.HAND_CONNECTIONS,
                    )

                    pts = np.array(
                        [[int(lm.x * w), int(lm.y * h)] for lm in hand_landmarks],
                        dtype=np.int32,
                    )
                    joined_tip, pinch_dist = find_joined_finger(
                        pts, pinch_threshold=pinch_threshold
                    )
                    detected_hands.append(
                        {
                            "lm": hand_landmarks,
                            "pts": pts,
                            "joined_tip": joined_tip,
                            "pinch_dist": pinch_dist,
                        }
                    )

                    if is_open_hand(hand_landmarks):
                        open_hands_px.append(pts)

            # 1) Two open hands -> Color Screen Fill between hands
            if len(open_hands_px) == 2:
                polygon = build_screen_polygon(open_hands_px[0], open_hands_px[1])
                if polygon is not None:
                    overlay = frame.copy()
                    color = get_cycling_bgr_color(speed=0.3)
                    cv2.fillPoly(overlay, [polygon], color)
                    cv2.polylines(
                        overlay,
                        [polygon],
                        isClosed=True,
                        color=(255, 255, 255),
                        thickness=2,
                    )
                    frame = cv2.addWeighted(overlay, 0.45, frame, 0.55, 0)
                    cv2.putText(
                        frame,
                        "SCREEN MODE: COLOR FILL ACTIVE",
                        (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (255, 255, 255),
                        2,
                    )

            # 2) Thumb + finger joined -> Visual UI Volume from fingertip distance
            pinched_hands = [
                hd for hd in detected_hands if hd["joined_tip"] is not None
            ]
            ui_active = False
            status_text = "Tip: Join thumb + a finger to adjust UI Volume | Open 2 hands for Color Screen"

            if pinched_hands:
                ui_active = True
                trigger_hand = pinched_hands[0]
                finger_label = FINGER_NAMES[trigger_hand["joined_tip"]]

                # Highlight joined thumb & finger tips
                cv2.circle(frame, tuple(trigger_hand["pts"][THUMB_TIP]), 8, (0, 255, 255), -1)
                cv2.circle(frame, tuple(trigger_hand["pts"][trigger_hand["joined_tip"]]), 8, (0, 255, 255), -1)

                if len(detected_hands) >= 2:
                    # Distance between the two hands' index fingertips
                    p1 = detected_hands[0]["pts"][INDEX_TIP]
                    p2 = detected_hands[1]["pts"][INDEX_TIP]
                    dist = pixel_distance(p1, p2)
                    cv2.line(frame, tuple(p1), tuple(p2), (0, 255, 180), 3)
                    cv2.circle(frame, tuple(p1), 7, (0, 255, 180), -1)
                    cv2.circle(frame, tuple(p2), 7, (0, 255, 180), -1)

                    # Map ~40px..380px hand-tip span -> 0%..100%
                    target_vol = ((dist - 40.0) / (380.0 - 40.0)) * 100.0
                    status_text = (
                        f"UI VOL ({finger_label} joined): 2-hand tip dist = {int(dist)}px"
                    )
                else:
                    # Single hand fallback: distance between thumb tip (4) and index tip (8)
                    p1 = trigger_hand["pts"][THUMB_TIP]
                    p2 = trigger_hand["pts"][INDEX_TIP]
                    dist = pixel_distance(p1, p2)
                    cv2.line(frame, tuple(p1), tuple(p2), (0, 255, 180), 3)

                    # Map ~20px..170px thumb-to-index spread -> 0%..100%
                    target_vol = ((dist - 20.0) / (170.0 - 20.0)) * 100.0
                    status_text = (
                        f"UI VOL ({finger_label} joined): single-hand spread = {int(dist)}px"
                    )

                target_vol = max(0.0, min(100.0, target_vol))
                smooth_volume = 0.75 * smooth_volume + 0.25 * target_vol

            draw_volume_ui(frame, smooth_volume, ui_active, status_text)

            cv2.imshow("Hand Screen & Visual UI Volume (Press Q to quit)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()