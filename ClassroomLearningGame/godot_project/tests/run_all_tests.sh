#!/bin/bash
# Usage: tests/run_all_tests.sh /path/to/godot     (run from godot_project/)
G=${1:-godot}
cd "$(dirname "$0")/.."
FAIL=0
echo "######## Python (detector + tracker)"; (cd ../python_camera && python3 test_python.py) || FAIL=1
echo "######## Godot logic + UI"; $G --headless --path . -s res://tests/run_tests.gd 2>&1 | grep -E "PASS|FAIL|RESULT|ERROR|==" ; [ ${PIPESTATUS[0]} -eq 0 ] || FAIL=1
echo "######## Godot <-> dashboard API (mock server)"
LOG=$(mktemp); python3 tests/mock_dashboard.py 8765 "$LOG" & MOCK=$!; sleep 1
$G --headless --path . -s res://tests/test_online.gd 2>&1 | grep -E "PASS|FAIL|DONE|ERROR|==" ; [ ${PIPESTATUS[0]} -eq 0 ] || FAIL=1
kill $MOCK 2>/dev/null
python3 - "$LOG" <<'PY' || FAIL=1
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
ans = [r for r in rows if r["path"].endswith("/answer/")]
fin = {r["body"]["student_id"]: r["body"] for r in rows if r["path"].endswith("/finish/")}
ok = True
def check(label, cond):
    global ok; print(("  PASS  " if cond else "  FAIL  ") + label); ok &= cond
check("15 answer posts (duplicates and no-responses not sent)", len(ans) == 15)
check("12 correct, 3 wrong (student 103)", sum(a["body"]["was_correct"] for a in ans) == 12)
check("6 finish posts", len(fin) == 6)
check("accuracy: 100 for 101,102,104,105; 0 for 103 and 106", all(fin[i]["score"] == 100 for i in (101,102,104,105)) and fin[103]["score"] == 0 and fin[106]["score"] == 0)
check("finished normally -> completed=true", all(f["completed"] is True for f in fin.values()))
sys.exit(0 if ok else 1)
PY
echo "######## Godot launches the Python bridge (UDP)"
$G --headless --path . -s res://tests/test_bridge.gd 2>&1 | grep -E "PASS|FAIL|DONE|ERROR|==" ; [ ${PIPESTATUS[0]} -eq 0 ] || FAIL=1
echo "######## Voice-over playback (generates a short test tone, removed afterwards)"
python3 - <<'PY'
import wave, struct, math
with wave.open("audio/vo/vo_test_tone.wav", "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b"".join(struct.pack("<h", int(8000*math.sin(i/12.0))) for i in range(int(22050*0.4))))
PY
$G --headless --path . --import >/dev/null 2>&1
$G --headless --path . -s res://tests/test_voice.gd 2>&1 | grep -E "PASS|FAIL|DONE|ERROR|==" ; [ ${PIPESTATUS[0]} -eq 0 ] || FAIL=1
rm -f audio/vo/vo_test_tone.wav audio/vo/vo_test_tone.wav.import
echo; [ $FAIL -eq 0 ] && echo "ALL TEST GROUPS PASSED" || echo "SOMETHING FAILED"
exit $FAIL
