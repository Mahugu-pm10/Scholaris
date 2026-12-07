"""
backend/seed_data.py

Populates the database with realistic demonstration accounts the first time
it is run, so a tester can explore every feature (including trend detection,
which needs 2+ semesters, and the single-semester fallback, which needs
exactly 1) without having to type in data first.

All demo accounts share the password "demo123" - this is stated clearly in
the README and on the login page. It is not meant to be secure; it is meant
to let an examiner log in in five seconds.
"""

from __future__ import annotations

from werkzeug.security import generate_password_hash

from .database import now_iso

DEMO_PASSWORD = "demo123"

_STUDENTS = [
    {
        "full_name": "Jane Wanjiru",
        "registration_number": "SCT/CS/001/2023",
        "course": "BSc. Computer Science",
        "year_of_study": 2,
        # Mirrors the assignment's own worked example: weak and declining in
        # Mathematics, strong and improving in Programming, across 3 semesters.
        "results": [
            (1, 1, "Mathematics I", 48),
            (1, 1, "Introduction to Programming", 74),
            (1, 1, "Communication Skills", 63),
            (1, 1, "Computer Organisation", 58),
            (1, 2, "Mathematics II", 41),
            (1, 2, "Data Structures and Algorithms", 79),
            (1, 2, "Communication Skills II", 60),
            (1, 2, "Discrete Mathematics", 45),
            (2, 1, "Mathematics III", 33),
            (2, 1, "Object Oriented Programming", 86),
            (2, 1, "Database Systems", 68),
            (2, 1, "Operating Systems", 57),
        ],
    },
    {
        "full_name": "Brian Kiplagat",
        "registration_number": "SCT/CS/002/2023",
        "course": "BSc. Information Technology",
        "year_of_study": 2,
        # A consistently strong, improving student - demonstrates the
        # "On Track" / positive-reinforcement path end to end.
        "results": [
            (1, 1, "Mathematics I", 66),
            (1, 1, "Introduction to Programming", 71),
            (1, 1, "Business Studies", 69),
            (1, 2, "Mathematics II", 70),
            (1, 2, "Web Development", 78),
            (1, 2, "Business Studies II", 73),
            (2, 1, "Networking Fundamentals", 81),
            (2, 1, "Database Systems", 76),
            (2, 1, "Statistics", 74),
        ],
    },
    {
        "full_name": "Faith Achieng",
        "registration_number": "SCT/CS/003/2024",
        "course": "BSc. Computer Science",
        "year_of_study": 1,
        # Only one semester on record - demonstrates the graceful
        # "insufficient data for a trend" and single-semester forecast path.
        "results": [
            (1, 1, "Mathematics I", 52),
            (1, 1, "Introduction to Programming", 59),
            (1, 1, "Communication Skills", 71),
            (1, 1, "Computer Organisation", 44),
        ],
    },
]


def seed_if_empty(db) -> None:
    existing = db.execute("SELECT COUNT(*) AS n FROM students").fetchone()["n"]
    if existing:
        return

    password_hash = generate_password_hash(DEMO_PASSWORD)
    for student in _STUDENTS:
        cur = db.execute(
            "INSERT INTO students (full_name, registration_number, course, year_of_study, "
            "password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                student["full_name"],
                student["registration_number"],
                student["course"],
                student["year_of_study"],
                password_hash,
                now_iso(),
            ),
        )
        student_id = cur.lastrowid
        for year, semester, unit_name, score in student["results"]:
            db.execute(
                "INSERT INTO results (student_id, academic_year, semester, unit_name, score, "
                "credit_hours, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (student_id, year, semester, unit_name, score, 1, now_iso()),
            )
    db.commit()
