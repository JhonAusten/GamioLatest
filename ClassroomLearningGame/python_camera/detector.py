"""Color-card detection. Returns the answer letter for the card held up in a zone, or None.

Red = A, Blue = B, Green = C, Yellow = D.

A card is accepted only when BOTH are true:
  1. its color matches (HSV ranges below), and
  2. the colored area is a 4-sided shape: a rectangle, which may be tilted or seen at an angle,
     and which is mostly filled with the card color.
Colored things that are not a 4-sided shape (clothes, skin, balls, hair, plants) are ignored.

HSV ranges are starting values: calibrate them with the real cards, webcam and classroom lighting.
"""
import cv2
import numpy as np

# Pass 1: the original, strict color ranges.
COLOR_RANGES = {
    "A": [((0, 100, 70), (10, 255, 255)), ((170, 100, 70), (180, 255, 255))],
    "B": [((95, 90, 60), (135, 255, 255))],
    "C": [((36, 70, 50), (90, 255, 255))],
    "D": [((15, 100, 100), (35, 255, 255))],
}
# Pass 2 (only used when pass 1 finds nothing): looser ranges for dim or washed-out light.
# They would let in more colored clutter, so the shape has to be a clearer rectangle.
RELAXED_RANGES = {
    "A": [((0, 70, 45), (10, 255, 255)), ((170, 70, 45), (180, 255, 255))],
    "B": [((95, 60, 35), (135, 255, 255))],
    "C": [((36, 50, 35), (90, 255, 255))],
    "D": [((15, 70, 70), (35, 255, 255))],
}

MIN_AREA = 1200            # pixels, rejects specks
MIN_QUALITY = 0.25         # share of the "expected card size" that must be reached
CARD_FRACTION = 0.12       # a card is expected to fill about 12% of its zone

# Settings that can be changed from camera_config.json ("detection": {...}).
SHAPE_CHECK = True         # False = color only, like the first version
RELAXED_PASS = True        # allow pass 2
MIN_SOLIDITY = 0.80        # how few dents the colored area may have (a hand or a finger on the card makes dents)
CLOSE_SIZE = 9             # gaps up to about this many pixels (glare, a fold, noise) are closed before measuring
MAX_EDGE_SHARE = 0.10      # a real card is seen whole: at most this share of its outline may run along the picture edge
MIN_SHAPE_SCORE = 0.55     # pass 1: how rectangle-like the colored area must be (0..1)
RELAXED_SHAPE_SCORE = 0.75 # pass 2: stricter, because the colors are looser

_KERNEL = np.ones((5, 5), np.uint8)
_OLD_ASPECT = (0.45, 2.2)            # the first version's width:height limits (used when SHAPE_CHECK is off)


def configure(settings):
    """Applies the optional "detection" block of camera_config.json."""
    global SHAPE_CHECK, RELAXED_PASS, MIN_SHAPE_SCORE, RELAXED_SHAPE_SCORE, MAX_EDGE_SHARE
    if not settings:
        return
    SHAPE_CHECK = bool(settings.get("shape_check", SHAPE_CHECK))
    RELAXED_PASS = bool(settings.get("relaxed_pass", RELAXED_PASS))
    MIN_SHAPE_SCORE = float(settings.get("min_shape_score", MIN_SHAPE_SCORE))
    RELAXED_SHAPE_SCORE = float(settings.get("relaxed_shape_score", RELAXED_SHAPE_SCORE))
    MAX_EDGE_SHARE = float(settings.get("max_edge_share", MAX_EDGE_SHARE))


def _order(points):
    """The 4 corners in a fixed order: top-left, top-right, bottom-right, bottom-left."""
    pts = np.array(points, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)


def quad_from_contour(contour):
    """If the contour is a 4-sided shape, returns (corners, score 0..1), otherwise (None, 0).

    Checks, in order:
      - the outline, with its dents filled in, simplifies to exactly 4 corners
      - it is not full of dents (solidity), so a hand or hair on its edge does not break it
      - the 4-corner shape and the real area agree (a circle or a blob does not)
      - the corners are close to right angles (a tilted card still passes) and the opposite
        sides are of similar length (a card seen at an angle still passes)
    """
    area = cv2.contourArea(contour)
    if area <= 0:
        return None, 0.0
    hull = cv2.convexHull(contour)
    hull_area = cv2.contourArea(hull)
    if hull_area <= 0:
        return None, 0.0
    solidity = area / hull_area
    if solidity < MIN_SOLIDITY:
        return None, 0.0

    perimeter = cv2.arcLength(hull, True)
    corners = None
    for factor in (0.02, 0.03, 0.045, 0.06):
        approx = cv2.approxPolyDP(hull, factor * perimeter, True)
        if len(approx) == 4:
            corners = approx.reshape(4, 2)
            break
    if corners is None:
        return None, 0.0
    quad = _order(corners)

    quad_area = cv2.contourArea(quad)
    if quad_area <= 0:
        return None, 0.0
    fill = min(area, quad_area) / max(area, quad_area)     # 1.0 = the 4 corners describe the shape exactly
    if fill < 0.82:
        return None, 0.0

    sides = [float(np.linalg.norm(quad[i] - quad[(i + 1) % 4])) for i in range(4)]
    if min(sides) < 8:
        return None, 0.0
    if min(sides[0], sides[2]) / max(sides[0], sides[2]) < 0.50 or min(sides[1], sides[3]) / max(sides[1], sides[3]) < 0.50:
        return None, 0.0
    long_side = (sides[0] + sides[2]) / 2.0
    short_side = (sides[1] + sides[3]) / 2.0
    if max(long_side, short_side) / min(long_side, short_side) > 2.6:
        return None, 0.0

    worst = 0.0
    for i in range(4):
        a = quad[(i - 1) % 4] - quad[i]
        b = quad[(i + 1) % 4] - quad[i]
        cosine = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
        angle = np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))
        worst = max(worst, abs(angle - 90.0))
    if worst > 38.0:
        return None, 0.0

    solidity_score = np.clip((solidity - 0.70) / 0.30, 0.0, 1.0)
    fill_score = np.clip((fill - 0.75) / 0.25, 0.0, 1.0)
    angle_score = 1.0 - np.clip(worst / 38.0, 0.0, 1.0)
    return quad, float(0.4 * solidity_score + 0.3 * fill_score + 0.3 * angle_score)


def _edge_share(contour, width, height):
    """How much of the shape's outline runs along the edge of the picture (0 = none, 1 = all of it)."""
    shape = np.zeros((height, width), dtype=np.uint8)
    cv2.drawContours(shape, [contour], -1, 255, -1)
    shape[2:-2, 2:-2] = 0                       # keep only the 2-pixel frame around the picture
    on_edge = cv2.countNonZero(shape) / 2.0
    return on_edge / max(cv2.arcLength(contour, True), 1.0)


def _candidates(hsv, ranges, min_shape, use_shape):
    height, width = hsv.shape[:2]
    found = []
    for answer, spans in ranges.items():
        mask = np.zeros((height, width), dtype=np.uint8)
        for lower, upper in spans:
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, np.array(lower), np.array(upper)))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, _KERNEL)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((CLOSE_SIZE, CLOSE_SIZE), np.uint8) if use_shape else _KERNEL)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < MIN_AREA:
                continue
            if not use_shape:                                   # first version: bounding box ratio only
                x, y, w, h = cv2.boundingRect(contour)
                if _OLD_ASPECT[0] <= w / max(h, 1) <= _OLD_ASPECT[1]:
                    found.append((answer, area, 1.0, np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]])))
                continue
            if _edge_share(contour, width, height) > MAX_EDGE_SHARE:
                continue                                        # cut off by the picture edge: a shirt, a wall, not a whole card
            quad, score = quad_from_contour(contour)
            if quad is None or score < min_shape:
                continue
            # the card should be mostly card color, not just an outline or a few colored scraps
            inside = np.zeros((height, width), dtype=np.uint8)
            cv2.fillConvexPoly(inside, quad.astype(np.int32), 255)
            covered = cv2.countNonZero(cv2.bitwise_and(mask, inside)) / max(cv2.contourArea(quad), 1.0)
            if covered < 0.65:
                continue
            found.append((answer, area, score, quad.astype(np.int32)))
    return found


def detect_card(frame):
    """Returns (answer | None, quality 0..1, the card's 4 corners | None)."""
    height, width = frame.shape[:2]
    hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV)

    candidates = _candidates(hsv, COLOR_RANGES, MIN_SHAPE_SCORE, SHAPE_CHECK)
    if not candidates and SHAPE_CHECK and RELAXED_PASS:
        candidates = _candidates(hsv, RELAXED_RANGES, RELAXED_SHAPE_SCORE, True)
    if not candidates:
        return None, 0.0, None

    candidates.sort(key=lambda item: item[1], reverse=True)
    best_answer, best_area, best_score, best_box = candidates[0]
    quality = min(best_area / (height * width * CARD_FRACTION), 1.0) * (0.6 + 0.4 * best_score)

    # A large region of a DIFFERENT color: ambiguous, report nothing.
    # (Several pieces of the same color are just one card that was split up.)
    for answer, area, _score, _box in candidates[1:]:
        if answer != best_answer and area >= best_area * 0.80:
            return None, quality, None
    if quality < MIN_QUALITY:
        return None, quality, None
    return best_answer, quality, best_box