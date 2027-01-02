extends Node
## Receives card events from the Python camera bridge over UDP (127.0.0.1:9999),
## can launch/stop that bridge itself, and owns the zone -> student assignment.
## inject_answer() feeds a simulated answer through the very same path.

signal answer_detected(data: Dictionary)
signal connection_changed(is_connected: bool)   # bridge heartbeat appeared / disappeared

const UDP_PORT := 9999
const HEARTBEAT_TIMEOUT_MS := 3500
const ZONE_IDS := ["C1_L", "C1_R", "C2_L", "C2_R"]
const FEED_PORT := 9998            # live pictures of each zone from the bridge
const FEED_STALE_MS := 1500        # no picture for this long = "No camera"

var udp := PacketPeerUDP.new()
var connected := false               # a bridge heartbeat was seen recently
var bridge_simulated := false        # the running bridge is the fake one (--simulate)
var camera_status: Dictionary = {}   # "1" -> true/false
var bridge_pid := -1
var listen_error := ""
var zone_assignments: Dictionary = {}   # zone_id -> student_id
var feed_udp := PacketPeerUDP.new()
var preview_enabled := true          # the bridge says whether it is sending pictures
var _feed_textures: Dictionary = {}  # zone_id -> ImageTexture
var _feed_time_ms: Dictionary = {}   # zone_id -> when the last picture arrived
var _last_heartbeat_ms := 0

func _ready() -> void:
	start_listening()

func start_listening() -> bool:
	_start_feed_listening()
	if udp.is_bound():
		return true
	var err := udp.bind(UDP_PORT, "127.0.0.1")
	if err != OK:
		listen_error = "Could not listen on UDP port %d (is another copy of the game running?)." % UDP_PORT
		push_warning(listen_error)
		return false
	listen_error = ""
	return true

func _process(_delta: float) -> void:
	if udp.is_bound():
		while udp.get_available_packet_count() > 0:
			_handle_packet(udp.get_packet().get_string_from_utf8())
	while feed_udp.is_bound() and feed_udp.get_available_packet_count() > 0:
		_handle_frame(feed_udp.get_packet())
	if connected and Time.get_ticks_msec() - _last_heartbeat_ms > HEARTBEAT_TIMEOUT_MS:
		connected = false
		camera_status.clear()
		connection_changed.emit(false)

func _handle_packet(text: String) -> void:
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("Invalid camera message.")
		return
	var data: Dictionary = parsed
	match data.get("type", ""):
		"answer":
			# an answer also proves the bridge is alive
			_mark_alive()
			answer_detected.emit(data)
		"status":
			_mark_alive()
			bridge_simulated = bool(data.get("simulate", false))
			preview_enabled = bool(data.get("preview", true))
			var cams = data.get("cameras", {})
			camera_status = cams if typeof(cams) == TYPE_DICTIONARY else {}

func _start_feed_listening() -> void:
	if feed_udp.is_bound():
		return
	if feed_udp.bind(FEED_PORT, "127.0.0.1") != OK:
		push_warning("Could not listen for camera pictures on UDP port %d." % FEED_PORT)

## One picture from the bridge: the first byte is the zone number, the rest is a small JPEG.
func _handle_frame(packet: PackedByteArray) -> void:
	if packet.size() < 8:
		return
	var zone_index := int(packet[0])
	if zone_index >= ZONE_IDS.size():
		return
	var image := Image.new()
	if image.load_jpg_from_buffer(packet.slice(1)) != OK:
		return
	var zone_id: String = ZONE_IDS[zone_index]
	var texture: ImageTexture = _feed_textures.get(zone_id)
	if texture != null and texture.get_width() == image.get_width() and texture.get_height() == image.get_height():
		texture.update(image)
	else:
		_feed_textures[zone_id] = ImageTexture.create_from_image(image)
	_feed_time_ms[zone_id] = Time.get_ticks_msec()

## The newest picture for a zone, or null when that camera is not sending (the UI shows "No camera").
func get_preview(zone_id: String) -> Texture2D:
	if Time.get_ticks_msec() - int(_feed_time_ms.get(zone_id, -100000)) > FEED_STALE_MS:
		return null
	return _feed_textures.get(zone_id)

func _mark_alive() -> void:
	_last_heartbeat_ms = Time.get_ticks_msec()
	if not connected:
		connected = true
		connection_changed.emit(true)

## True when the bridge is up and BOTH cameras report a picture.
func all_cameras_ok() -> bool:
	if not connected or camera_status.is_empty():
		return false
	for key in camera_status:
		if not camera_status[key]:
			return false
	return true

# ------------------------------------------------------------ launching Python
func find_bridge_script() -> String:
	var project_dir := ProjectSettings.globalize_path("res://")
	var exe_dir := OS.get_executable_path().get_base_dir()
	var candidates := [
		exe_dir.path_join("python_camera/camera_bridge.exe"),
		project_dir.path_join("../python_camera/camera_bridge.py").simplify_path(),   # running from the editor
		exe_dir.path_join("python_camera/camera_bridge.py"),                          # exported game
		exe_dir.path_join("../python_camera/camera_bridge.py").simplify_path(),
	]
	for path in candidates:
		if FileAccess.file_exists(path):
			return path
	return ""

func find_python(script_path: String) -> String:
	var folder := script_path.get_base_dir()
	for venv_python in [folder.path_join(".venv/Scripts/python.exe"), folder.path_join(".venv/bin/python")]:
		if FileAccess.file_exists(venv_python):
			return venv_python
	return "python" if OS.get_name() == "Windows" else "python3"

func is_bridge_running() -> bool:
	return bridge_pid > 0 and OS.is_process_running(bridge_pid)

## Returns "" on success or a message for the teacher.
func launch_bridge(simulate: bool = false) -> String:
	if is_bridge_running():
		return ""
	if not start_listening():
		return listen_error
	_forget_camera_state()   # only a fresh message from the new camera program counts as "connected"
	var script := find_bridge_script()
	if script == "":
		return "Could not find python_camera/camera_bridge.py next to the game."
	var program := script
	var args := ["--parent-pid", str(OS.get_process_id())]
	if not script.ends_with(".exe"):   # a .py file needs Python to run it
		program = find_python(script)
		args.push_front(script)
	if simulate:
		args.append("--simulate")
	bridge_pid = OS.create_process(program, args)
	if bridge_pid <= 0:
		bridge_pid = -1
		return "Could not start Python. Is it installed (and is the python_camera .venv set up)?"
	return ""
	
## Forgets everything the camera program reported (and any messages still waiting in the sockets).
func _forget_camera_state() -> void:
	connected = false
	bridge_simulated = false
	camera_status.clear()
	_feed_textures.clear()
	_feed_time_ms.clear()
	while udp.is_bound() and udp.get_available_packet_count() > 0:
		udp.get_packet()
	while feed_udp.is_bound() and feed_udp.get_available_packet_count() > 0:
		feed_udp.get_packet()

## Switches the cameras off (when a session ends) and tells the listeners they are gone.
func shutdown_cameras() -> void:
	var was_connected := connected
	stop_bridge()
	_forget_camera_state()
	if was_connected:
		connection_changed.emit(false)

func stop_bridge() -> void:
	if bridge_pid > 0:
		if OS.is_process_running(bridge_pid):
			OS.kill(bridge_pid)
		bridge_pid = -1

func _exit_tree() -> void:
	stop_bridge()
	feed_udp.close()

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		stop_bridge()

# ------------------------------------------------------------ simulation + zones
func inject_answer(zone_id: String, answer: String, confidence: float = 1.0) -> void:
	answer_detected.emit({
		"type": "answer",
		"camera_id": 0,
		"zone_id": zone_id,
		"answer": answer,
		"confidence": confidence,
		"timestamp": Time.get_unix_time_from_system(),
		"simulated": true,
	})

func assign_students(group: Array) -> void:
	zone_assignments.clear()
	for i in mini(group.size(), ZONE_IDS.size()):
		zone_assignments[ZONE_IDS[i]] = group[i]["id"]

func get_student_from_zone(zone_id: String) -> int:
	return int(zone_assignments.get(zone_id, -1))

func get_zone_for_student(student_id: int) -> String:
	for zone_id in zone_assignments:
		if zone_assignments[zone_id] == student_id:
			return zone_id
	return ""
