extends Node

## Students ranked by score, then correct answers, then name. Tied students share a rank.
func get_ranked_students() -> Array:
	var results: Array = []
	var scores: Dictionary = ScoreManager.get_scores()

	for student_id in scores:
		var s: Dictionary = scores[student_id]
		var attempts: int = s["correct"] + s["incorrect"] + s["no_response"]
		var accuracy := 0
		if attempts > 0:
			accuracy = int(round(100.0 * s["correct"] / attempts))
		results.append({
			"id": student_id,
			"name": s["name"],
			"score": s["score"],
			"correct": s["correct"],
			"incorrect": s["incorrect"],
			"no_response": s["no_response"],
			"answered": s["answered"],
			"accuracy": accuracy,
		})

	results.sort_custom(func(a, b):
		if a["score"] != b["score"]:
			return a["score"] > b["score"]
		if a["correct"] != b["correct"]:
			return a["correct"] > b["correct"]
		return str(a["name"]) < str(b["name"])
	)

	for i in results.size():
		if i > 0 and results[i]["score"] == results[i - 1]["score"] and results[i]["correct"] == results[i - 1]["correct"]:
			results[i]["rank"] = results[i - 1]["rank"]
		else:
			results[i]["rank"] = i + 1
	return results
