"""
Configuration for Scholaris - AI Academic Advisory Agent.

All settings can be overridden with environment variables, which keeps the
default configuration safe to run out-of-the-box for a classroom
demonstration while still being production-sane.
"""

import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class Config:
    # Flask requires a secret key to sign session cookies. In a real
    # deployment this MUST be set via the SCHOLARIS_SECRET_KEY environment
    # variable. A fallback is provided so the demo runs without any setup.
    SECRET_KEY = os.environ.get("SCHOLARIS_SECRET_KEY", "dev-secret-key-change-me-scholaris")

    # SQLite keeps the project dependency-free (no external database server
    # to install) while still being a genuine relational database.
    DATABASE_PATH = os.environ.get(
        "SCHOLARIS_DATABASE", os.path.join(BASE_DIR, "instance", "scholaris.sqlite3")
    )

    # Populate the database with demo accounts and sample academic records
    # the first time the app starts, so a lecturer can explore the system
    # immediately without entering data by hand.
    SEED_DEMO_DATA = os.environ.get("SCHOLARIS_SEED_DEMO", "1") != "0"

    # Grade classification bands follow the common Kenyan university scale.
    GRADE_BANDS = (
        (70.0, "First Class Honours"),
        (60.0, "Second Class Honours (Upper Division)"),
        (50.0, "Second Class Honours (Lower Division)"),
        (40.0, "Pass"),
        (0.0, "Fail"),
    )

    # A mark below this value, in isolation, is always treated as a weak
    # subject regardless of how the rest of the student's record looks.
    ABSOLUTE_WEAK_THRESHOLD = 50.0
    # A mark this many percentage points below the student's own overall
    # average is treated as a relative weakness even if it clears 50%.
    RELATIVE_WEAK_GAP = 10.0
    # A mark at/above this value AND this many points above the student's
    # own average is treated as a strength worth reinforcing.
    ABSOLUTE_STRONG_THRESHOLD = 70.0
    RELATIVE_STRONG_GAP = 5.0
