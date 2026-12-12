extends SceneTree
## Needs audio/vo/vo_test_tone.wav (run_all_tests.sh creates and removes it).

var failures = 0
func check(label: String, ok: bool, extra: String = "") -> void:
	if ok:
		print("  PASS  ", label)
	else:
		failures += 1
		print("  FAIL  ", label, "  ", extra)

func _initialize() -> void:
	await process_frame
	var VO = root.get_node("VoiceOver")
	print("== a real audio file plays and the game can wait for it")
	check("recording is found", VO._stream_for("vo_test_tone") != null)
	VO.play("vo_test_tone")
	check("busy while the line plays", VO.busy())
	var waited = 0
	while VO.busy() and waited < 300:
		await create_timer(0.02).timeout
		waited += 1
	check("not busy once the line has finished", not VO.busy(), "waited %d" % waited)
	VO.play_sequence(["vo_test_tone", "vo_missing", "vo_test_tone"])
	check("a sequence starts", VO.busy())
	VO.stop()
	check("stop() cuts it off", not VO.busy())
	print("\nDONE failures=", failures)
	quit(1 if failures > 0 else 0)
