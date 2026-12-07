"""
backend/engine/analysis.py

Rule-based analysis of a student's academic record: grouping results into
semesters and subjects, and classifying performance using transparent,
explainable thresholds rather than an opaque model.

Design note: every function here takes and returns plain dicts/lists (never
a Flask or database object) so the whole reasoning engine can be imported
and unit-tested with nothing more than the Python standard library -- see
tests/test_engine.py. This separation is deliberate: it is what lets us
*prove* the advice is driven by the student's actual numbers, and it is what
lets an examiner read the decision logic without having to run a server.
"""

from __future__ import annotations

from typing import Mapping, Sequence

DEFAULT_GRADE_BANDS = (
    (70.0, "First Class Honours"),
    (60.0, "Second Class Honours (Upper Division)"),
    (50.0, "Second Class Honours (Lower Division)"),
    (40.0, "Pass"),
    (0.0, "Fail"),
)


def _semester_key(row: Mapping) -> tuple:
    return (int(row["academic_year"]), int(row["semester"]))


def _semester_label(year: int, semester: int) -> str:
    return f"Year {year}, Semester {semester}"


def overall_average(results: Sequence[Mapping]) -> float | None:
    """Credit-weighted overall average across every recorded unit."""
    if not results:
        return None
    weights = [max(int(r["credit_hours"] or 1), 1) for r in results]
    total_weight = sum(weights)
    if total_weight == 0:
        return None
    weighted_sum = sum(float(r["score"]) * w for r, w in zip(results, weights))
    return weighted_sum / total_weight


def semester_summary(results: Sequence[Mapping]) -> list[dict]:
    """Group results by (academic_year, semester) in chronological order."""
    buckets: dict[tuple, list[Mapping]] = {}
    for r in results:
        buckets.setdefault(_semester_key(r), []).append(r)

    summary = []
    for index, key in enumerate(sorted(buckets.keys())):
        year, semester = key
        rows = buckets[key]
        avg = overall_average(rows)
        summary.append(
            {
                "index": index,  # 0-based chronological order, used for trend maths
                "academic_year": year,
                "semester": semester,
                "label": _semester_label(year, semester),
                "average": round(avg, 2) if avg is not None else None,
                "unit_count": len(rows),
                "units": sorted(
                    [
                        {
                            "id": r["id"] if "id" in r.keys() else None,
                            "unit_name": r["unit_name"],
                            "score": float(r["score"]),
                        }
                        for r in rows
                    ],
                    key=lambda u: u["unit_name"].lower(),
                ),
            }
        )
    return summary


def subject_stats(results: Sequence[Mapping]) -> list[dict]:
    """
    Group results by subject/unit name (case-insensitive) and compute each
    subject's average and its own attempt-by-attempt trend. A unit recorded
    across more than one semester gets its own trend label independent of
    the student's overall trend, since a student can be improving in one
    subject while declining overall, or vice versa.
    """
    buckets: dict[str, list[Mapping]] = {}
    display_name: dict[str, str] = {}
    for r in results:
        key = r["unit_name"].strip().lower()
        buckets.setdefault(key, []).append(r)
        display_name.setdefault(key, r["unit_name"].strip())

    subjects = []
    for key, rows in buckets.items():
        rows_sorted = sorted(rows, key=_semester_key)
        scores = [float(r["score"]) for r in rows_sorted]
        avg = sum(scores) / len(scores)

        trend, delta = "single_attempt", None
        if len(scores) >= 2:
            delta = scores[-1] - scores[0]
            trend = "improving" if delta >= 5 else "declining" if delta <= -5 else "stable"

        subjects.append(
            {
                "unit_name": display_name[key],
                "average": round(avg, 2),
                "latest_score": scores[-1],
                "attempts": [
                    {
                        "label": _semester_label(int(r["academic_year"]), int(r["semester"])),
                        "score": float(r["score"]),
                    }
                    for r in rows_sorted
                ],
                "trend": trend,
                "trend_delta": round(delta, 2) if delta is not None else None,
            }
        )

    subjects.sort(key=lambda s: s["average"])
    return subjects


def classify_grade(average: float, bands: Sequence[tuple] = DEFAULT_GRADE_BANDS) -> str:
    for threshold, label in bands:
        if average >= threshold:
            return label
    return bands[-1][1]


def classify_subjects(
    subjects: Sequence[dict],
    overall_avg: float,
    *,
    absolute_weak_threshold: float = 50.0,
    relative_weak_gap: float = 10.0,
    absolute_strong_threshold: float = 70.0,
    relative_strong_gap: float = 5.0,
) -> dict:
    """
    Separate subjects into weak / strong / moderate using two independent,
    named rules, so the explanation can say *which* rule fired:

      - absolute rule:  a mark below the pass mark is always a weakness.
      - relative rule:  a mark well below the student's own average is a
                         weakness even if it technically "passes", because
                         it is dragging the student's record down.

    Strength requires clearing both an absolute distinction threshold *and*
    sitting meaningfully above the student's own average, so an already
    high-achieving student isn't told every subject is a "strength".
    """
    weak, strong, moderate = [], [], []

    for s in subjects:
        avg = s["average"]
        gap = round(avg - overall_avg, 2)
        reasons = []

        is_weak = False
        if avg < absolute_weak_threshold:
            is_weak = True
            reasons.append(
                f"it stands at {avg:.1f}%, below the {absolute_weak_threshold:.0f}% pass mark"
            )
        if avg < overall_avg - relative_weak_gap:
            is_weak = True
            reasons.append(
                f"it is {abs(gap):.1f} points below your own overall average of "
                f"{overall_avg:.1f}%, a significant internal gap"
            )

        is_strong = (
            avg >= absolute_strong_threshold and avg >= overall_avg + relative_strong_gap
        )

        entry = {**s, "gap_from_average": gap}

        if is_weak:
            entry["reasons"] = reasons
            weak.append(entry)
        elif is_strong:
            entry["reasons"] = [
                f"it is {gap:.1f} points above your overall average and above the "
                f"{absolute_strong_threshold:.0f}% distinction threshold"
            ]
            strong.append(entry)
        else:
            moderate.append(entry)

    weak.sort(key=lambda s: s["average"])
    strong.sort(key=lambda s: -s["average"])
    return {"weak": weak, "strong": strong, "moderate": moderate}


def linear_trend(points: Sequence[tuple]) -> dict | None:
    """
    Ordinary least-squares slope/intercept through a handful of (x, y)
    points, written out by hand so that charting a 2-6 point trend line
    does not require pulling in a numerical computing library.
    """
    n = len(points)
    if n < 2:
        return None
    mean_x = sum(p[0] for p in points) / n
    mean_y = sum(p[1] for p in points) / n
    num = sum((p[0] - mean_x) * (p[1] - mean_y) for p in points)
    den = sum((p[0] - mean_x) ** 2 for p in points)
    if den == 0:
        return {"slope": 0.0, "intercept": mean_y}
    slope = num / den
    return {"slope": slope, "intercept": mean_y - slope * mean_x}


def detect_overall_trend(semesters: Sequence[dict]) -> dict:
    valid = [s for s in semesters if s["average"] is not None]
    if len(valid) < 2:
        return {
            "status": "insufficient_data",
            "label": "insufficient_data",
            "message": "At least two recorded semesters are needed to detect a trend. "
            "Add another semester's results to unlock trend and prediction features.",
        }

    fit = linear_trend([(s["index"], s["average"]) for s in valid])
    slope = fit["slope"]

    if slope >= 1.5:
        label = "improving"
        message = (
            f"Your semester average is rising by roughly {slope:.1f} points per "
            f"semester based on your {len(valid)} recorded semesters."
        )
    elif slope <= -1.5:
        label = "declining"
        message = (
            f"Your semester average is falling by roughly {abs(slope):.1f} points per "
            f"semester based on your {len(valid)} recorded semesters. This is worth "
            f"addressing before it compounds further."
        )
    else:
        label = "stable"
        message = (
            f"Your semester average has stayed roughly consistent across your "
            f"{len(valid)} recorded semesters (change of {slope:+.1f} points/semester)."
        )

    return {"status": "ok", "label": label, "slope": round(slope, 2), "message": message}


def overall_risk_level(overall_avg: float, weak_count: int, trend_label: str) -> dict:
    """
    Combine three explainable signals - current standing, breadth of
    weakness, and direction of travel - into one headline status. The
    score itself is never shown to the student; only the plain-language
    reasons behind it are, because a bare number ("risk score: 4") explains
    nothing.
    """
    score = 0
    reasons = []

    if overall_avg < 40:
        score += 3
        reasons.append("your overall average is below the 40% pass mark")
    elif overall_avg < 50:
        score += 2
        reasons.append("your overall average is in the 40-49% pass-but-weak range")
    elif overall_avg < 60:
        score += 1
        reasons.append("your overall average sits in the lower second-class band")

    if weak_count >= 3:
        score += 2
        reasons.append(f"{weak_count} subjects are currently flagged as weak")
    elif weak_count >= 1:
        score += 1
        reasons.append(f"{weak_count} subject(s) are currently flagged as weak")

    if trend_label == "declining":
        score += 2
        reasons.append("your performance is trending downward across semesters")
    elif trend_label == "improving":
        score -= 1
        reasons.append("your performance is trending upward across semesters")

    if score >= 5:
        status = "At Risk"
    elif score >= 3:
        status = "Needs Attention"
    elif score >= 1:
        status = "Satisfactory"
    else:
        status = "On Track"
        reasons = reasons or ["no weaknesses or negative trends were detected in your record"]

    return {"status": status, "reasons": reasons}
