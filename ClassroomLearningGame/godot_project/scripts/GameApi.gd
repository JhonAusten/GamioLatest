extends Node
## Talks to the Flask dashboard (same endpoints the old client used):
##   GET  /api/session/<code>/roster/      GET /api/session/<code>/questions/
##   POST /api/session/<code>/answer/      POST /api/session/<code>/finish/

var base_url := "http://127.0.0.1:8000"
var session_code := ""

var pending := 0      # requests still in flight
var sent := 0         # requests the server accepted
var failures := 0     # requests that failed
var last_error := ""

func reset_stats() -> void:
	pending = 0
	sent = 0
	failures = 0
	last_error = ""

## Returns the parsed JSON dictionary. On any problem the dictionary has an "_error" key.
func request_json(path: String, method: int = HTTPClient.METHOD_GET, body: Dictionary = {}) -> Dictionary:
	var http := HTTPRequest.new()
	http.timeout = 8.0
	add_child(http)
	var payload := "" if method == HTTPClient.METHOD_GET else JSON.stringify(body)
	var err := http.request(base_url + path, ["Content-Type: application/json"], method, payload)
	if err != OK:
		http.queue_free()
		return {"_error": "Could not start the request (error %d). Check the server address." % err}
	var res: Array = await http.request_completed
	http.queue_free()

	if res[0] != HTTPRequest.RESULT_SUCCESS:
		return {"_error": "Cannot reach the dashboard at %s. Is it running?" % base_url}
	var parsed = JSON.parse_string((res[3] as PackedByteArray).get_string_from_utf8())
	var out: Dictionary = parsed if typeof(parsed) == TYPE_DICTIONARY else {}
	if int(res[1]) >= 400:
		out["_error"] = str(out.get("error", "Server error %d" % int(res[1])))
	return out

func join_session(code: String) -> Dictionary:
	var roster := await request_json("/api/session/%s/roster/" % code)
	if roster.has("_error"):
		return {"ok": false, "error": roster["_error"]}
	var quiz := await request_json("/api/session/%s/questions/" % code)
	if quiz.has("_error"):
		return {"ok": false, "error": quiz["_error"]}
	return {
		"ok": true,
		"students": roster.get("students", []),
		"questions": quiz.get("questions", []),
		"theme": quiz.get("theme", "Quiz"),
		"settings": quiz.get("settings", {}),
	}

func latest_session() -> Dictionary:
	return await request_json("/api/latest-session/")
	
func post_answer(student_id: int, was_correct: bool) -> void:
	_post("/api/session/%s/answer/" % session_code, {"student_id": student_id, "was_correct": was_correct})

func post_finish(student_id: int, score: int, completed: bool) -> void:
	_post("/api/session/%s/finish/" % session_code, {"student_id": student_id, "score": score, "completed": completed})

## Tells the dashboard the game is over, after all the results have been sent.
func post_end() -> void:
	var path := "/api/session/%s/end/" % session_code
	while pending > 0:
		await get_tree().process_frame
	_post(path, {})

func _post(path: String, body: Dictionary) -> void:
	pending += 1
	var result := await request_json(path, HTTPClient.METHOD_POST, body)
	pending -= 1
	if result.has("_error"):
		failures += 1
		last_error = str(result["_error"])
	else:
		sent += 1
