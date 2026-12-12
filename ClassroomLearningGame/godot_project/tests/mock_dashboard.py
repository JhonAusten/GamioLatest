"""Tiny stand-in for the Flask dashboard, same URLs and JSON shapes. Logs every POST to a file."""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

LOG = sys.argv[2]
ROSTER = {"students": [{"id": 100 + i, "name": f"Pupil {i}", "color_hex": "#E8493C", "gender": "Male", "face_image": "x.png"} for i in range(1, 7)]}
QUIZ = {"theme": "Shapes", "questions": [
    {"text": "How many sides has a triangle?", "options": ["3", "4", "5", "6"], "correct": 0},
    {"text": "True or false: a circle has corners.", "options": ["True", "False"], "correct": 1},
    {"text": "Which shape has 4 equal sides?", "options": ["Square", "Triangle", "Circle", "Oval"], "correct": 0},
]}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/api/session/ABC123/roster/": return self._send(200, ROSTER)
        if self.path == "/api/session/ABC123/questions/": return self._send(200, QUIZ)
        self._send(404, {"error": "Session not found or inactive"})
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = json.loads(self.rfile.read(n) or b"{}")
        if not self.path.startswith("/api/session/ABC123/"):
            return self._send(404, {"error": "Session not found or inactive"})
        with open(LOG, "a") as f: f.write(json.dumps({"path": self.path, "body": body}) + "\n")
        self._send(200, {"ok": True})

HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
