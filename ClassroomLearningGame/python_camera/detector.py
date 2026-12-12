"""Color-card detection (MVP). Returns the answer letter for the dominant card
in an image, or None when nothing clear is visible.

Red = A, Blue = B, Green = C, Yellow = D.
HSV ranges are starting values: calibrate them with the real cards, webcam and
classroom lighting.
"""
import cv2
import numpy as np

COLOR_RANGES = {
    "A": [((0, 100, 70), (10, 255, 255)), ((170, 100, 70), (180, 255, 255))],
    "B": [((95, 90, 60), (135, 255, 255))],
    "C": [((36, 70, 50), (90, 255, 255))],
    "D": [((15, 100, 100), (35, 255, 255))],
}

MIN_AREA = 1200            # pixels, rejects specks
MIN_QUALITY = 0.25         # share of the "expected card size" that must be reached
CARD_FRACTION = 0.12       # a card is expected to fill about 12% of its zone
_KERNEL = np.ones((5, 5), np.uint8)


def detect_card(frame):
    """Returns (answer | None, quality 0..1, bounding box | None)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    height, width = frame.shape[:2]
    candidates = []

    for answer, ranges in COLOR_RANGES.items():
        mask = np.zeros((height, width), dtype=np.uint8)
        for lower, upper in ranges:
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, np.array(lower), np.array(upper)))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, _KERNEL)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _KERNEL)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < MIN_AREA:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if not 0.45 <= w / max(h, 1) <= 2.2:
                continue
            candidates.append((answer, area, (x, y, w, h)))

    if not candidates:
        return None, 0.0, None

    candidates.sort(key=lambda item: item[1], reverse=True)
    best_answer, best_area, best_box = candidates[0]
    quality = min(best_area / (height * width * CARD_FRACTION), 1.0)

    # Two similarly large colored regions: ambiguous, report nothing.
    if len(candidates) > 1 and candidates[1][1] >= best_area * 0.80:
        return None, quality, None
    if quality < MIN_QUALITY:
        return None, quality, None
    return best_answer, quality, best_box
