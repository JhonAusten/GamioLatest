"""Lesson file -> text -> Gemini -> validated multiple-choice questions."""
import io
import json

from flask import current_app

from constants import DEFAULT_QUESTIONS_FALLBACK

LEVEL_PROFILES = {
    "Preschool": {
        "audience": "preschool children (ages 3-5)",
        "style": "Use very short, simple sentences and concrete everyday ideas. "
                 "Keep every answer option to one to four words.",
    },
    "Elementary": {
        "audience": "elementary school children (ages 6-12)",
        "style": "Use simple, clear sentences and age-appropriate vocabulary. Keep answer options short.",
    },
}


def extract_text(filename, data):
    """Pull plain text out of an uploaded PDF, DOCX or PPTX (bytes in, string out)."""
    name = filename.lower()
    stream = io.BytesIO(data)
    try:
        if name.endswith(".pdf"):
            from pypdf import PdfReader
            return "\n".join((page.extract_text() or "") for page in PdfReader(stream).pages)
        if name.endswith(".docx"):
            import docx
            return "\n".join(p.text for p in docx.Document(stream).paragraphs)
        if name.endswith(".pptx"):
            from pptx import Presentation
            runs = []
            for slide in Presentation(stream).slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        runs.append(shape.text)
            return "\n".join(runs)
    except Exception as exc:
        print("[ai_quiz] could not read the file:", exc)
    return ""


def _valid(q):
    return (isinstance(q.get("options"), list) and len(q["options"]) == 4
            and isinstance(q.get("correct"), int) and 0 <= q["correct"] < 4 and q.get("text"))


def generate_questions(lesson_text, level_group, num_questions=15):
    """Returns a list of {'text', 'options', 'correct'}. Falls back to a starter set on any failure."""
    return generate_with_status(lesson_text, level_group, num_questions)[0]


def generate_with_status(lesson_text, level_group, num_questions=15):
    """Returns (questions, problem). `problem` is "" when Gemini produced the questions, otherwise a
    short reason why the sample questions were used instead, so the teacher can be told."""
    api_key = current_app.config["GEMINI_API_KEY"]
    if not api_key:
        print("[ai_quiz] skipped: no GEMINI_API_KEY. Using the fallback questions.")
        return DEFAULT_QUESTIONS_FALLBACK, "no Gemini API key is set in the .env file next to the program"
    if not lesson_text.strip():
        print("[ai_quiz] skipped: no readable text. Using the fallback questions.")
        return DEFAULT_QUESTIONS_FALLBACK, "no readable text was found in the file (a scanned or image-only file cannot be read)"

    profile = LEVEL_PROFILES.get(level_group, LEVEL_PROFILES["Elementary"])
    prompt = f"""You are writing a quiz for {profile['audience']} based on the lesson content below.

Create exactly {num_questions} multiple-choice questions. Each question must have
exactly 4 answer options, with exactly one correct answer. {profile['style']} Base every
question directly on the lesson content provided - do not invent facts not present in it.

Respond with ONLY valid JSON, no markdown formatting, no explanation, matching
this exact schema:

{{"questions": [{{"text": "question text", "options": ["opt1", "opt2", "opt3", "opt4"], "correct": 0}}]}}

"correct" is the zero-based index of the right answer in "options".

Lesson content:
\"\"\"
{lesson_text[:8000]}
\"\"\"
"""
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=current_app.config["GEMINI_MODEL"], contents=prompt,
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_level="low"),
                response_mime_type="application/json"))
        raw = response.text.strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(raw)
        # Gemini may wrap the answer in a list, or send the list of questions by itself
        if isinstance(data, list) and data and isinstance(data[0], dict) and "questions" in data[0]:
            data = data[0]
        if isinstance(data, dict):
            data = data.get("questions", [])
        questions = [q for q in data if isinstance(q, dict) and _valid(q)]
        if not questions:
            print("[ai_quiz] Gemini answered, but no usable questions. Using the fallback questions.")
            return DEFAULT_QUESTIONS_FALLBACK, "Gemini answered, but not in a usable format"
        return questions, ""
    except Exception as exc:
        print("[ai_quiz] generation failed:", exc)
        return DEFAULT_QUESTIONS_FALLBACK, f"Gemini request failed: {str(exc)[:160]}"
