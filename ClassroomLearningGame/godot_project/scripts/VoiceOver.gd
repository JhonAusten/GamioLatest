extends Node
## Spoken instructions. Each line is an audio file in res://audio/vo/ named after its id
## (vo_get_ready.ogg, .wav or .mp3). A missing file is skipped silently, so the game
## works before the recordings exist.
##
## A line may have variants vo_all_correct.ogg, vo_all_correct_2.ogg, vo_all_correct_3.ogg;
## one of the existing files is chosen at random so the voice does not repeat itself.

const FOLDER := "res://audio/vo/"
const EXTENSIONS := ["ogg", "wav", "mp3"]

## The scripts for the voice actor. Keep ids and file names in sync with VOICEOVER_SCRIPTS.xlsx.
const LINES := {
	"vo_welcome": "Welcome to the quiz! Get your answer cards ready.",
	"vo_next_question": "Here comes the next question!",
	"vo_get_ready": "Get ready! Keep your cards down.",
	"vo_answer_now": "Show your answer card now!",
	"vo_time_low": "Five seconds left!",
	"vo_time_up": "Time's up!",
	"vo_answer_a": "The correct answer is A. Red!",
	"vo_answer_b": "The correct answer is B. Blue!",
	"vo_answer_c": "The correct answer is C. Green!",
	"vo_answer_d": "The correct answer is D. Yellow!",
	"vo_all_correct": "Amazing! Everyone got it right!",
	"vo_try_again": "Good try! Let's learn it together.",
	"vo_lower_cards": "Lower your cards, please.",
	"vo_paused": "The game is paused.",
	"vo_resumed": "Let's keep going!",
	"vo_camera_lost": "The camera stopped working. Please wait for your teacher.",
	"vo_session_end": "That's the end of the quiz. Great job, everyone!",
}

var volume_db := 0.0:
	set(value):
		volume_db = value
		if _player:
			_player.volume_db = value

var _player: AudioStreamPlayer
var _queue: Array = []

func _ready() -> void:
	_player = AudioStreamPlayer.new()
	_player.volume_db = volume_db
	add_child(_player)
	_player.finished.connect(_play_next)

## Say one line now, cutting off whatever is being said.
func play(id: String) -> void:
	play_sequence([id])

## Say several lines one after another, cutting off whatever is being said.
func play_sequence(ids: Array) -> void:
	stop()
	_queue = ids.duplicate()
	_play_next()

func stop() -> void:
	_queue.clear()
	if _player:
		_player.stop()

## True while a line is playing or waiting its turn.
func busy() -> bool:
	return _player != null and (_player.playing or not _queue.is_empty())

func _play_next() -> void:
	while not _queue.is_empty():
		var stream := _stream_for(str(_queue.pop_front()))
		if stream != null:
			_player.stream = stream
			_player.play()
			return   # the next line starts when this one finishes

## Picks the file for an id (or one of its _2, _3 variants). Returns null when no file exists.
func _stream_for(id: String) -> AudioStream:
	var found: Array = []
	for suffix in ["", "_2", "_3"]:
		for extension in EXTENSIONS:
			var path := "%s%s%s.%s" % [FOLDER, id, suffix, extension]
			if ResourceLoader.exists(path):
				found.append(path)
				break
	if found.is_empty():
		return null
	return load(found.pick_random()) as AudioStream

## Ids from LINES that have no recording yet (handy while you are still recording).
func list_missing() -> Array:
	var missing: Array = []
	for id in LINES:
		if _stream_for(id) == null:
			missing.append(id)
	return missing
