# Scholaris — AI-Powered Student Academic Advisory Agent

A web application that behaves like an experienced academic advisor: a student
enters their registration details and academic marks, and Scholaris analyses
the record, explains *why* specific subjects need attention, forecasts likely
future performance, generates a personalised improvement plan, and answers
follow-up questions conversationally — all grounded in that student's actual
recorded results.

This is one of three independent applications in this assignment. It has its
own backend, frontend, dependencies and database, and runs completely on its
own.

## Why this is genuine decision support, not a CRUD dashboard

Every number Scholaris shows is accompanied by the reasoning that produced it:

- **Rule-based expert system** (`backend/engine/analysis.py`): a subject is
  flagged "weak" by one of two named, explainable rules — it is below the
  50% pass mark, or it sits well below the student's own average — and the
  system always states which rule fired and by how much. "Strong" subjects
  require clearing a distinction threshold *and* a lead over the student's
  own average, so a strong student isn't told every subject is a strength.
- **Predictive analysis** (`backend/engine/predictor.py`): an ordinary
  least-squares trend line through the student's own recorded semester
  averages projects next semester's likely average and classification, with
  an honest confidence level ("Low" / "Moderate" / "Good" depending on how
  much history exists) and a fallback heuristic for students with only one
  semester on record. Predictions are always phrased as estimates, never
  guarantees.
- **Recommendation engine** (`backend/engine/recommendations.py`): a small
  knowledge base maps subject areas (mathematics, programming, sciences,
  business, communication, law, etc.) to concrete study strategies and
  learning resources, with a sensible generic fallback for unrecognised
  subjects.
- **Conversational advisor** (`backend/engine/chatbot.py`): a rule-based
  intent parser recognises dozens of phrasings ("Which subjects should I
  concentrate on?", "Am I likely to improve next semester?", "How am I doing
  in Mathematics?") and answers by reading the student's own computed
  analysis — never a generic or canned response.

The reasoning engine has **zero dependency on Flask or the database** — it is
plain Python taking and returning dictionaries — which is what makes it
possible to unit test it directly (see `tests/test_engine.py`) and to audit
the decision logic independently of the web layer.

## Features

- Student registration and login (registration number + password)
- Semester-by-semester marks entry, with dynamic add/remove unit rows
- Dashboard: overall average, classification band, advisory status, trend
  chart, subject-average chart, weak/strong subject cards with reasoning
- Personalised improvement plan with prioritised, explained action steps
- Downloadable PDF academic performance report
- Interactive advisor chatbot with suggested starter questions
- Realistic seeded demo accounts covering three different scenarios
- Server-side input validation with clear error messages throughout

## Project structure

```
student-academic-advisory-agent/
├── backend/
│   ├── app.py              Flask routes and application factory
│   ├── config.py           Configuration (thresholds, grade bands, paths)
│   ├── database.py         SQLite connection handling and schema
│   ├── seed_data.py        Demo account + sample data seeding
│   ├── reports.py          PDF report generation (ReportLab)
│   └── engine/
│       ├── analysis.py         Performance analysis & weak/strong classification
│       ├── predictor.py        Trend-based performance forecasting
│       ├── recommendations.py  Study-strategy knowledge base
│       └── chatbot.py          Conversational advisor
├── frontend/
│   ├── templates/          Jinja2 HTML pages
│   └── static/css, static/js
├── tests/
│   └── test_engine.py      Standalone tests for the reasoning engine
├── instance/                (SQLite database is created here at runtime)
├── run.py                   Application entry point
├── requirements.txt
└── README.md
```

## Installation and running

Requires **Python 3.9+**. No external database or internet connection is
needed to run the app itself (only your browser needs one, to load Google
Fonts and the Chart.js library from a CDN).

```bash
cd student-academic-advisory-agent

# 1. Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
python run.py
```

Then open **http://127.0.0.1:5001** in your browser. The database
(`instance/scholaris.sqlite3`) and three demo accounts are created
automatically the first time you run it.

To stop the server, press `Ctrl+C`. To reset all data, delete
`instance/scholaris.sqlite3` and restart.

### Running the automated tests

```bash
python -m unittest discover -s tests -v
```

These 19 tests exercise the analysis, prediction, recommendation and chatbot
logic directly, independent of the web server.

## Demo accounts

Password for every demo account: **`demo123`** (also shown on the home page,
with one-click login buttons).

| Registration number | Name | Scenario |
|---|---|---|
| `SCT/CS/001/2023` | Jane Wanjiru | 3 semesters; weak & declining in Mathematics, strong & improving in Programming — mirrors the assignment's own worked example |
| `SCT/CS/002/2023` | Brian Kiplagat | 2 semesters; consistently strong and improving — demonstrates the positive / "On Track" path |
| `SCT/CS/003/2024` | Faith Achieng | Only 1 semester recorded — demonstrates the "insufficient data for a trend" and single-semester forecast fallback |

You can also register your own account from scratch and enter your own
marks to see the system respond to fresh input.

## Example questions to ask the advisor chatbot

- "Which subjects should I concentrate on?"
- "Am I likely to improve next semester?"
- "What's my overall average?"
- "What are my strongest subjects?"
- "How am I doing in Mathematics?" (or any subject name from your record)
- "Any resources for [subject]?"
- "Am I at risk of failing?"

## Design notes

- **SQLite** is used directly via Python's standard library (no ORM), so the
  only third-party dependencies are Flask and ReportLab — there is no
  external database server to install.
- **Grade classification** follows the common university scale: First Class
  (70%+), Second Class Upper (60–69%), Second Class Lower (50–59%), Pass
  (40–49%), Fail (below 40%). This can be adjusted in `backend/config.py`.
- The forecast is a **transparent statistical projection**, not a machine
  learning black box, because the assignment specifically calls for
  explainable predictions a student and lecturer can both verify by hand.
- Units are matched **by exact name** across semesters for subject-level
  trend detection. "Mathematics I", "Mathematics II" and "Mathematics III"
  are treated as distinct units (as they usually are in a real curriculum,
  with different content and unit codes), while a unit retaken under the
  same name is correctly tracked as one subject with its own trend.

## Troubleshooting

- **Port already in use**: set a different port, e.g. `PORT=5050 python run.py`.
- **`pip install` fails**: ensure you're using Python 3.9+ and that your
  virtual environment is activated.
- **Charts don't appear**: the dashboard loads Chart.js from a CDN, so an
  internet connection is needed in the browser (not on the server).
