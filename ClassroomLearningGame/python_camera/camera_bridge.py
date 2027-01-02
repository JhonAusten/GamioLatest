"""Camera bridge: reads two webcams, finds answer cards in four fixed zones
(C1_L, C1_R, C2_L, C2_R) and sends JSON datagrams to Godot over UDP.

    python camera_bridge.py                 normal use (Godot launches this for you)
    python camera_bridge.py --preview       also show what each camera sees
    python camera_bridge.py --list-cameras  find working device indexes
    python camera_bridge.py --simulate      no cameras: send fake answers (for testing)

Messages (one JSON object per UDP packet):
    {"type": "answer", "camera_id": 1, "zone_id": "C1_L", "answer": "A",
     "confidence": 0.91, "timestamp": 1793850000.0}
    {"type": "status", "simulate": false, "cameras": {"1": true, "2": false}}   (about once a second)

The bridge reports physical zones only. Godot decides which student is in which zone.
"""
import argparse
import json
import os
import random
import socket
import sys
import time

from tracker import ZoneTracker

HERE = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
ZONE_IDS = ["C1_L", "C1_R", "C2_L", "C2_R"]
PREVIEW_PORT = 9998   # live pictures of each zone go here (the answers still go to udp_port)


def zone_id_for(camera_id, name):
    """A zone called C1_L, C1_R, C2_L or C2_R is used as it is, so one camera can hold all four.
    The old names "left" and "right" become C<camera>_L and C<camera>_R."""
    return name if name in ZONE_IDS else f"C{camera_id}_{name[0].upper()}"


def load_config(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parent_alive(pid):
    """True while the Godot process that launched us is still running."""
    if pid <= 0:
        return True
    try:
        if sys.platform == "win32":
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return False
            code = ctypes.c_ulong()
            kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel32.CloseHandle(handle)
            return code.value == 259  # STILL_ACTIVE
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def crop_zone(frame, coordinates):
    height, width = frame.shape[:2]
    left, top, right, bottom = coordinates
    return frame[int(top * height):int(bottom * height), int(left * width):int(right * width)]

def feed_crop(roi, aspect, focus_y):
    """The part of a zone picture to show above the student: a band with the wanted width:height ratio.
    focus_y: 0 = take the band from the top of the zone, 1 = from the bottom (0.35 = upper middle)."""
    height, width = roi.shape[:2]
    if height <= 0 or width <= 0:
        return None
    band = int(round(width / aspect))
    if band <= height:
        top = int(round((height - band) * focus_y))
        return roi[top:top + band, :]
    narrow = int(round(height * aspect))      # zone is wider than the ratio: trim the sides instead
    left = (width - narrow) // 2
    return roi[:, left:left + narrow]

class Sender:
    def __init__(self, host, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addr = (host, port)

    def send(self, payload):
        try:
            self.sock.sendto(json.dumps(payload).encode("utf-8"), self.addr)
        except OSError:
            pass  # Godot not listening yet; just keep going

    def send_bytes(self, data):
        try:
            self.sock.sendto(data, self.addr)
        except OSError:
            pass


def list_cameras():
    import cv2
    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    for index in range(6):
        cap = cv2.VideoCapture(index, backend)
        ok = cap.isOpened() and cap.read()[0]
        print(f"device_index {index}: {'WORKS' if ok else 'not available'}")
        cap.release()


def run_simulation(sender, parent_pid):
    print("Simulated camera bridge running (no real cameras).")
    last_status = 0.0
    while parent_alive(parent_pid):
        now = time.time()
        if now - last_status >= 1.0:
            sender.send({"type": "status", "simulate": True, "preview": False, "cameras": {"1": True, "2": True}})
            last_status = now
        zone = random.choice(ZONE_IDS)
        sender.send({
            "type": "answer", "camera_id": 1 if zone.startswith("C1") else 2, "zone_id": zone,
            "answer": random.choice("ABCD"), "confidence": 0.9, "timestamp": now,
        })
        time.sleep(0.15)


def run_cameras(config, sender, parent_pid, preview):
    import cv2
    import numpy as np
    import detector
    from detector import detect_card
    detector.configure(config.get("detection", {}))

    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    stable = int(config.get("stable_frames", 8))
    absent = int(config.get("absent_frames", 5))
    # Look a little beyond each zone's sides for the card (a share of the zone's width). A card held
    # near the line between two zones then still counts, for the zone that holds its middle.
    zone_padding = float(config.get("zone_padding", 0.0))

    captures = {}
    for cam in config["cameras"]:
        cap = cv2.VideoCapture(cam["device_index"], backend)
        if cap.isOpened():
            if cam.get("fourcc"):        # e.g. "MJPG": many webcams only reach 30 pictures a second in HD with it
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*str(cam["fourcc"])[:4]))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(cam.get("width", 640)))
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(cam.get("height", 480)))
            captures[cam["camera_id"]] = cap
            print(f"Camera {cam['camera_id']} opened (device {cam['device_index']}), "
                  f"{int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}.")
        else:
            print(f"WARNING: camera {cam['camera_id']} (device {cam['device_index']}) could not be opened.")

    # live picture of each student's zone (shown above their animal in the game)
    feed = config.get("camera_preview", {})
    show_feed = bool(feed.get("enabled", True))
    feed_sender = Sender(config.get("udp_host", "127.0.0.1"), int(feed.get("port", PREVIEW_PORT)))
    feed_gap = 0.7 / max(1, int(feed.get("fps", 15)))   # 0.7: the loop reads two cameras in turn, so be generous
    feed_width = int(feed.get("width", 240))
    feed_quality = int(feed.get("jpeg_quality", 60))
    feed_aspect = float(feed.get("aspect", 0.75))      # width:height of the picture; 0.75 = tall, almost the whole zone
    feed_focus = float(feed.get("focus_y", 0.35))
    feed_mirror = bool(feed.get("mirror", False))      # true = left and right swapped, like a mirror
    feed_upside_down = bool(feed.get("upside_down", False))   # true = turned around 180 degrees
    last_feed = {}
    trackers = {}
    for cam in config["cameras"]:
        for side in cam["zones"]:
            trackers[zone_id_for(cam["camera_id"], side)] = ZoneTracker(stable, absent)

    camera_ok = {cam["camera_id"]: cam["camera_id"] in captures for cam in config["cameras"]}
    last_status = 0.0
    print("Camera bridge running.")

    try:
        while True:
            now = time.time()
            if now - last_status >= 1.0:
                if not parent_alive(parent_pid):
                    break
                sender.send({"type": "status", "simulate": False, "preview": show_feed,
                             "cameras": {str(k): v for k, v in camera_ok.items()}})
                last_status = now

            for cam in config["cameras"]:
                camera_id = cam["camera_id"]
                cap = captures.get(camera_id)
                if cap is None:
                    continue
                success, frame = cap.read()
                camera_ok[camera_id] = bool(success)
                if not success:
                    continue

                frame_h, frame_w = frame.shape[:2]
                for side, coordinates in cam["zones"].items():
                    zone_id = zone_id_for(camera_id, side)
                    l, t, r, b = coordinates
                    pad = (r - l) * zone_padding
                    look = (max(0.0, l - pad), t, min(1.0, r + pad), b)     # where to look for the card
                    origin = (int(look[0] * frame_w), int(look[1] * frame_h))
                    roi = crop_zone(frame, coordinates)                      # the zone itself (picture above the student)
                    if show_feed and zone_id in ZONE_IDS and now - last_feed.get(zone_id, 0.0) >= feed_gap:
                        last_feed[zone_id] = now
                        picture = feed_crop(roi, feed_aspect, feed_focus)
                        if picture is not None and picture.size:
                            small = cv2.resize(picture, (feed_width, max(1, int(feed_width / feed_aspect))),
                                               interpolation=cv2.INTER_AREA)
                            if feed_upside_down:
                                small = cv2.rotate(small, cv2.ROTATE_180)
                            if feed_mirror:
                                small = cv2.flip(small, 1)
                            ok, jpeg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, feed_quality])
                            if ok:
                                feed_sender.send_bytes(bytes([ZONE_IDS.index(zone_id)]) + jpeg.tobytes())
                    answer, quality, box = detect_card(crop_zone(frame, look))
                    if box is not None and zone_padding > 0:
                        middle = (origin[0] + float(box[:, 0].mean())) / frame_w
                        if not (l <= middle < r):          # the card's middle is in the neighbouring zone
                            answer, quality, box = None, 0.0, None
                    result = trackers[zone_id].update(answer, quality)
                    if result is not None:
                        sender.send({"type": "answer", "camera_id": camera_id, "zone_id": zone_id,
                                     "answer": result[0], "confidence": result[1], "timestamp": time.time()})
                    if preview:
                        cv2.rectangle(frame, (int(l * frame_w), int(t * frame_h)), (int(r * frame_w) - 1, int(b * frame_h) - 1), (255, 255, 255), 2)
                        if box is not None:      # outline of the 4-sided card that was recognized
                            cv2.polylines(frame, [(box + origin).astype(np.int32)], True, (0, 255, 0), 3)
                        label = f"{zone_id}: {answer or '-'} ({trackers[zone_id].state})"
                        cv2.putText(frame, label, (int(l * frame_w) + 6, int(t * frame_h) + 22),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                if preview:
                    cv2.imshow(f"Camera {camera_id}", frame)

            if preview and (cv2.waitKey(1) & 0xFF) == ord("q"):
                break
            time.sleep(0.005)
    finally:
        for cap in captures.values():
            cap.release()
        if preview:
            cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=os.path.join(HERE, "camera_config.json"))
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--list-cameras", action="store_true")
    parser.add_argument("--parent-pid", type=int, default=0, help="exit when this process (Godot) ends")
    args = parser.parse_args()

    if args.list_cameras:
        list_cameras()
        return

    config = load_config(args.config)
    sender = Sender(config.get("udp_host", "127.0.0.1"), int(config.get("udp_port", 9999)))
    if args.simulate:
        run_simulation(sender, args.parent_pid)
    else:
        run_cameras(config, sender, args.parent_pid, args.preview)


if __name__ == "__main__":
    main()
