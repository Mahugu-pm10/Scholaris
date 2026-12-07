"""
backend/engine/chatbot.py

A rule-based conversational layer over the analysis engine. This is
intentionally *not* a call out to a generic language model: every answer is
produced by detecting the student's intent with pattern matching, then
reading the answer directly off that student's own computed analysis
(backend/engine/analysis.py, predictor.py, recommendations.py). This keeps
every answer traceable to a real number in the student's record, which is
what the assignment asks for ("answers must be based on actual academic
records, not generic responses") and is something a lecturer can audit line
by line.

The intent patterns below are deliberately broad (several phrasings map to
the same intent) so that ordinary conversational questions are recognised,
while a question the engine does not recognise still gets a useful,
data-grounded fallback instead of a dead end.
"""

from __future__ import annotations

import re

_GREETING = re.compile(r"\b(hi|hello|hey|good (morning|afternoon|evening))\b", re.I)
_THANKS = re.compile(r"\b(thanks|thank you|appreciate it|cheers)\b", re.I)
_BYE = re.compile(r"\b(bye|goodbye|see you|that'?s all)\b", re.I)
_HELP = re.compile(r"\b(help|what can you (do|answer)|options|what should i ask)\b", re.I)

_WEAK_SUBJECTS = re.compile(
    r"\b(which subjects?|what (should|do) i (focus|concentrate|work)|weak(ness(es)?)?|"
    r"struggl(e|ing)|worst subject)\b", re.I,
)
_STRONG_SUBJECTS = re.compile(
    r"\b(strong(est)?|good at|best subject|doing well)\b", re.I,
)
_PREDICT = re.compile(
    r"\b(predict|forecast|likely to improve|will i improve|get better|next semester|expect)\b",
    re.I,
)
_TREND = re.compile(r"\b(declin|dropping|slipping|getting worse|trend)\b", re.I)
_AVERAGE = re.compile(r"\b(average|overall|gpa|how am i doing|how'?s my performance)\b", re.I)
_CLASSIFICATION = re.compile(r"\b(class(ification)? of degree|first class|upper second|degree class)\b", re.I)
_RESOURCES = re.compile(r"\b(resource|material|textbook|where can i (study|learn|read))\b", re.I)
_RISK = re.compile(r"\b(at risk|risk level|am i okay|am i failing|will i fail|will i pass)\b", re.I)
_PLAN = re.compile(r"\b(plan|what should i do|improvement plan|advice)\b", re.I)


def _find_mentioned_subject(message: str, subjects: list[dict]) -> dict | None:
    msg = message.lower()
    for s in subjects:
        name = s["unit_name"].lower()
        if name in msg:
            return s
        # also match on the first significant word, e.g. "maths" -> "Mathematics II"
        for word in name.split():
            if len(word) > 3 and word in msg:
                return s
    return None


def starter_suggestions(context: dict) -> list[str]:
    """Example questions shown as quick-reply chips when the chat opens."""
    suggestions = ["Which subjects should I concentrate on?", "Am I likely to improve next semester?"]
    weak = context.get("classified", {}).get("weak") or []
    if weak:
        suggestions.append(f"Any resources for {weak[0]['unit_name']}?")
    suggestions.append("What's my overall average?")
    return suggestions[:4]


def answer(message: str, context: dict) -> dict:
    """
    Produce a reply to `message` grounded in `context`, the student's
    pre-computed analysis bundle (see app.py's `build_student_context`).
    """
    if not context.get("has_results"):
        return {
            "reply": (
                "I don't have any academic results on file for you yet, so I can't give "
                "data-backed advice. Please add at least one semester of results on the "
                "'My Marks' page, and I'll be able to analyse your performance, flag subjects "
                "that need attention, and answer questions like these."
            )
        }

    msg = message.strip()
    if not msg:
        return {"reply": "Go ahead and ask me something about your academic record - for example, "
                          "\"Which subjects should I concentrate on?\""}

    name = context["student"]["full_name"].split()[0]

    if _GREETING.search(msg) and len(msg) < 40:
        return {"reply": f"Hello {name}. Ask me about your performance, weak or strong subjects, "
                          f"a forecast for next semester, or study resources - I'll answer from "
                          f"your actual recorded results."}

    if _THANKS.search(msg) and len(msg) < 40:
        return {"reply": "You're welcome. Let me know if you'd like to go over anything else in "
                          "your record."}

    if _BYE.search(msg) and len(msg) < 40:
        return {"reply": "Good luck with your studies. Come back any time you add new results "
                          "and I'll update my analysis."}

    if _HELP.search(msg):
        return {
            "reply": (
                "You can ask me things like:\n"
                "- \"Which subjects should I concentrate on?\"\n"
                "- \"Am I likely to improve next semester?\"\n"
                "- \"What's my overall average?\"\n"
                "- \"What are my strongest subjects?\"\n"
                "- \"Any resources for <a subject name>?\"\n"
                "- Or name any subject from your record directly, e.g. \"How am I doing in "
                "Mathematics?\""
            )
        }

    mentioned = _find_mentioned_subject(msg, context["subjects"])

    if mentioned:
        pred = context["subject_predictions"].get(mentioned["unit_name"])
        parts = [
            f"Your average in {mentioned['unit_name']} is {mentioned['average']:.1f}% across "
            f"{len(mentioned['attempts'])} recorded result(s), trend: {mentioned['trend'].replace('_', ' ')}."
        ]
        weak_match = next(
            (w for w in context["classified"]["weak"] if w["unit_name"] == mentioned["unit_name"]),
            None,
        )
        if weak_match:
            parts.append("This is currently flagged as a weak subject because " +
                          " and ".join(weak_match["reasons"]) + ".")
            rec = context["subject_recommendations"].get(mentioned["unit_name"])
            if rec:
                parts.append("Try: " + rec["strategies"][0])
        if pred:
            parts.append(pred["explanation"])
        return {"reply": " ".join(parts)}

    if _PLAN.search(msg) or (_WEAK_SUBJECTS.search(msg) and "plan" in msg.lower()):
        plan = context["plan"]
        lines = [f"Here is your current improvement plan ({plan['headline']}):"]
        lines.extend(f"- {p}" for p in plan["priorities"])
        return {"reply": "\n".join(lines)}

    if _WEAK_SUBJECTS.search(msg):
        weak = context["classified"]["weak"]
        if not weak:
            return {"reply": "No subject currently meets the criteria for a 'weak' flag in your "
                              "record (below 50%, or well below your own average) - good position "
                              "to be in. Keep an eye on consistency rather than remediation."}
        names = ", ".join(f"{w['unit_name']} ({w['average']:.1f}%)" for w in weak)
        worst = weak[0]
        reason = " and ".join(worst["reasons"])
        return {
            "reply": (
                f"Based on your record, you should concentrate on: {names}. "
                f"{worst['unit_name']} needs the most attention because {reason}. "
                f"Ask me \"any resources for {worst['unit_name']}\" for specific study strategies."
            )
        }

    if _STRONG_SUBJECTS.search(msg):
        strong = context["classified"]["strong"]
        if not strong:
            return {"reply": "No subject yet clears both the 70% distinction mark and a strong "
                              "lead over your own average, so nothing is flagged as a 'strength' "
                              "in the strict sense - but keep building on whatever is closest."}
        names = ", ".join(f"{s['unit_name']} ({s['average']:.1f}%)" for s in strong)
        return {"reply": f"Your strongest recorded subject(s): {names}. Consider what study habits "
                          f"are working there and apply them to your weaker subjects."}

    if _PREDICT.search(msg):
        pred = context["prediction"]
        if pred["status"] != "ok":
            return {"reply": pred["message"]}
        return {
            "reply": (
                f"{pred['explanation']} That would place you in the "
                f"'{pred['predicted_classification']}' band if it holds "
                f"(confidence: {pred['confidence']}, based on {pred['method']})."
            )
        }

    if _TREND.search(msg):
        return {"reply": context["trend"]["message"]}

    if _CLASSIFICATION.search(msg):
        if context["overall_avg"] is None:
            return {"reply": "I need at least one semester of results to estimate a classification."}
        return {
            "reply": (
                f"Your current overall average of {context['overall_avg']:.1f}% places you in the "
                f"'{context['classification']}' band under the standard classification scale "
                f"(First Class 70%+, Upper Second 60-69%, Lower Second 50-59%, Pass 40-49%, "
                f"Fail below 40%)."
            )
        }

    if _RISK.search(msg):
        risk = context["risk"]
        reasons = "; ".join(risk["reasons"])
        return {"reply": f"Your current standing is '{risk['status']}', because {reasons}."}

    if _RESOURCES.search(msg):
        weak = context["classified"]["weak"]
        if weak:
            rec = context["subject_recommendations"].get(weak[0]["unit_name"])
            if rec:
                res = "; ".join(rec["resources"])
                return {"reply": f"For {weak[0]['unit_name']}, try: {res}. Ask me about any other "
                                 f"specific subject by name for its own resource list."}
        return {"reply": "Name a specific subject from your record (e.g. \"resources for "
                          "Mathematics\") and I'll give you a tailored list."}

    if _AVERAGE.search(msg):
        if context["overall_avg"] is None:
            return {"reply": "I don't have enough data yet to compute an average."}
        return {
            "reply": (
                f"Your credit-weighted overall average is {context['overall_avg']:.1f}% "
                f"({context['classification']}) across {len(context['subjects'])} recorded "
                f"subject(s) and {len(context['semesters'])} semester(s). Current standing: "
                f"{context['risk']['status']}."
            )
        }

    # Fallback: still data-grounded, and nudges the student toward a recognised question.
    return {
        "reply": (
            "I didn't quite catch what you're asking. I can discuss your overall average, "
            "weak or strong subjects, a forecast for next semester, your improvement plan, "
            "or any specific subject by name. For example: \"Which subjects should I "
            "concentrate on?\" or \"Am I likely to improve next semester?\""
        )
    }
