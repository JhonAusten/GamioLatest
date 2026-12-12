"""Optional demo data: one teacher (demo / demo1234), four classes, students, quizzes and scores.

Usage:  python seed_demo.py
"""
import random

from werkzeug.security import generate_password_hash

from app import app
from constants import COLOR_PALETTE, FEMALE_FACES, MALE_FACES, level_group_for_grade
from db import execute, query, transaction

STUDENTS = {
    ("Preschool", "Hope"): [("Mariane Vertudes", "Female"), ("John Cabornay", "Male"), ("Jade Felicidario", "Female"),
                            ("Rose Rama", "Female")],
    ("Kindergarten", "Light"): [("Lia Santos", "Female"), ("Marco Reyes", "Male"), ("Tina Cruz", "Female")],
    ("Grade 1", "Faith"): [("Miguel Santos", "Male"), ("Ella Cruz", "Female"), ("Paolo Reyes", "Male")],
    ("Grade 4", "Joy"): [("Andrea Lim", "Female"), ("Carlo Dela Cruz", "Male"), ("Bea Navarro", "Female"),
                         ("Jerome Tan", "Male")],
}

QUIZZES = {
    "Preschool": ("Shapes and Colors", "Math", [
        ("Which shape is round and has no corners?", ["Circle", "Square", "Triangle", "Star"], 0),
        ("Which shape has 3 sides?", ["Circle", "Square", "Triangle", "Star"], 2),
        ("Which shape has 4 equal sides?", ["Circle", "Square", "Triangle", "Star"], 1),
    ]),
    "Elementary": ("Fractions Fun", "Math", [
        ("What is 1/2 + 1/4?", ["3/4", "2/6", "1/6", "2/4"], 0),
        ("Which fraction is the largest?", ["1/8", "1/2", "1/4", "1/5"], 1),
        ("Which fraction equals 1/2?", ["2/4", "1/3", "3/4", "2/3"], 0),
    ]),
}


def main():
    with app.app_context():
        if query("SELECT id FROM teachers WHERE username='demo'", one=True):
            print("The demo teacher already exists. Nothing to do.")
            return

        teacher_id = execute(
            "INSERT INTO teachers (username, email, password_hash, first_name, last_name, class_name) "
            "VALUES ('demo', 'demo@example.com', %s, 'Demo', 'Teacher', 'Grade 1 - Faith')",
            (generate_password_hash("demo1234"),))

        quiz_ids = {}
        for level, (title, subject, items) in QUIZZES.items():
            with transaction() as cur:
                cur.execute("INSERT INTO quizzes (teacher_id, title, subject, level_group, source_filename, is_published) "
                            "VALUES (%s, %s, %s, %s, %s, 1)", (teacher_id, title, subject, level, f"{title.lower()}.pdf"))
                quiz_id = cur.lastrowid
                for i, (text, options, correct) in enumerate(items):
                    cur.execute("INSERT INTO questions (quiz_id, text, sort_order) VALUES (%s, %s, %s)", (quiz_id, text, i))
                    qid = cur.lastrowid
                    for j, option in enumerate(options):
                        cur.execute("INSERT INTO answer_options (question_id, text, is_correct, sort_order) "
                                    "VALUES (%s, %s, %s, %s)", (qid, option, int(j == correct), j))
            quiz_ids[level] = quiz_id

        for (grade, section), people in STUDENTS.items():
            class_id = execute("INSERT INTO school_classes (teacher_id, grade, section) VALUES (%s, %s, %s)",
                               (teacher_id, grade, section))
            level = level_group_for_grade(grade)
            for i, (name, gender) in enumerate(people):
                color_name, color_hex = COLOR_PALETTE[i % len(COLOR_PALETTE)]
                student_id = execute(
                    "INSERT INTO students (teacher_id, class_id, name, grade, gender, face_image, color_name, color_hex, "
                    "points, badges) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (teacher_id, class_id, name, grade, gender,
                     random.choice(MALE_FACES if gender == "Male" else FEMALE_FACES),
                     color_name, color_hex, random.randint(8, 30), random.randint(0, 4)))
                execute("INSERT INTO quiz_attempts (quiz_id, student_id, score) VALUES (%s, %s, %s)",
                        (quiz_ids[level], student_id, random.randint(40, 100)))
        print("Demo data ready. Sign in with  demo / demo1234")


if __name__ == "__main__":
    main()
