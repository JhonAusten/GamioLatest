"""Per-zone state machine. Pure Python (no OpenCV) so it can be unit-tested.

ARMED -> DETECTING -> (answer sent) -> WAITING_FOR_REMOVAL -> ARMED
A zone only re-arms after the card has been gone for `absent_frames` frames, so a
card held up from the previous question can never count as the next answer.
"""


class ZoneTracker:
    def __init__(self, stable_frames=8, absent_frames=5):
        self.stable_frames = stable_frames
        self.absent_frames = absent_frames
        self.state = "ARMED"
        self.history = []
        self.absent = 0

    def update(self, answer, quality):
        """Feed one frame's detection. Returns (answer, confidence) when an
        answer should be sent, otherwise None."""
        if self.state == "WAITING_FOR_REMOVAL":
            if answer is None:
                self.absent += 1
                if self.absent >= self.absent_frames:
                    self.state = "ARMED"
                    self.absent = 0
            else:
                self.absent = 0
            return None

        if answer is None:
            self.history.clear()
            self.state = "ARMED"
            return None

        self.state = "DETECTING"
        self.history.append((answer, quality))
        self.history = self.history[-self.stable_frames:]
        if len(self.history) == self.stable_frames and len({a for a, _ in self.history}) == 1:
            confidence = sum(q for _, q in self.history) / len(self.history)
            self.history.clear()
            self.state = "WAITING_FOR_REMOVAL"
            self.absent = 0
            return answer, round(confidence, 3)
        return None
