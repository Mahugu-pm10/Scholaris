"""
backend/engine/predictor.py

Forecasts likely future academic performance from a student's own history.

This is deliberately a transparent statistical forecast (linear
extrapolation of recorded semester averages, with a documented fallback for
students who only have one semester on record) rather than a machine-learning
black box - the assignment calls for *explainable* predictions, and "my
average rose 4 points over your last 3 semesters, so I project roughly a
4-point rise again" is something a student and a lecturer can both verify by
hand. Every prediction is returned with a confidence band and plain-language
caveats, and is never phrased as a guarantee.
"""

from __future__ import annotations

from typing import Sequence

from .analysis import classify_grade, linear_trend


def _confidence_from_sample_size(n: int) -> str:
    if n >= 5:
        return "Good"
    if n >= 3:
        return "Moderate"
    return "Low"


def predict_next_semester(semesters: Sequence[dict], weak_subject_count: int) -> dict:
    """
    Project the student's next semester average.

    - 0 semesters on record: nothing to predict yet.
    - 1 semester on record: no trend can be fitted, so we fall back to the
      single recorded average, nudged down slightly for every current weak
      subject (an explicit, documented heuristic, not a disguised guess),
      and flag confidence as Low.
    - 2+ semesters: ordinary least-squares projection one step ahead.
    """
    valid = [s for s in semesters if s["average"] is not None]

    if not valid:
        return {
            "status": "insufficient_data",
            "message": "Record at least one semester of results to generate a forecast.",
        }

    if len(valid) == 1:
        base = valid[0]["average"]
        adjustment = -2.0 * weak_subject_count
        predicted = max(0.0, min(100.0, base + adjustment))
        return {
            "status": "ok",
            "predicted_average": round(predicted, 1),
            "predicted_classification": classify_grade(predicted),
            "confidence": "Low",
            "method": "single-semester heuristic",
            "explanation": (
                f"Only one semester is on record, so no trend line can be fitted yet. "
                f"This estimate starts from your recorded average of {base:.1f}% and "
                f"adjusts it slightly for {weak_subject_count} current weak subject(s). "
                f"Add a second semester of results for a trend-based forecast."
            ),
        }

    fit = linear_trend([(s["index"], s["average"]) for s in valid])
    next_index = valid[-1]["index"] + 1
    predicted = fit["slope"] * next_index + fit["intercept"]
    predicted = max(0.0, min(100.0, predicted))

    return {
        "status": "ok",
        "predicted_average": round(predicted, 1),
        "predicted_classification": classify_grade(predicted),
        "confidence": _confidence_from_sample_size(len(valid)),
        "method": "linear trend across recorded semesters",
        "explanation": (
            f"Based on a straight-line trend through your {len(valid)} recorded semester "
            f"averages (change of {fit['slope']:+.1f} points per semester), the projected "
            f"average for your next semester is {predicted:.1f}%. This is an estimate from "
            f"historical pattern, not a guaranteed result -- it does not know about a "
            f"change in effort, course difficulty, or circumstances."
        ),
    }


def predict_subject(subject: dict) -> dict | None:
    """Per-subject forecast, only offered when a subject has 2+ attempts."""
    attempts = subject["attempts"]
    if len(attempts) < 2:
        return None

    points = [(i, a["score"]) for i, a in enumerate(attempts)]
    fit = linear_trend(points)
    predicted = max(0.0, min(100.0, fit["slope"] * len(attempts) + fit["intercept"]))

    return {
        "unit_name": subject["unit_name"],
        "predicted_score": round(predicted, 1),
        "confidence": _confidence_from_sample_size(len(attempts)),
        "explanation": (
            f"{subject['unit_name']} has moved from {attempts[0]['score']:.0f}% to "
            f"{attempts[-1]['score']:.0f}% across {len(attempts)} recorded attempts "
            f"(trend: {subject['trend']}). Projected next score: {predicted:.1f}%."
        ),
    }
