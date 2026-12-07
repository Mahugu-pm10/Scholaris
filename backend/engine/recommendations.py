"""
backend/engine/recommendations.py

A small, explicit knowledge base mapping subject areas to study strategies
and learning resources, plus the logic that turns a weak-subject finding
into a personalised, reasoned recommendation. This is the "expert system"
half of Scholaris: a human academic advisor's accumulated rules of thumb,
encoded so they can be applied consistently and explained on demand.

Matching is keyword-based against the unit name a student actually typed in
(e.g. "Calculus II", "Intro to Programming"), with a generic fallback for
any subject that doesn't match a known category, so the system degrades
gracefully instead of failing on an unrecognised unit name.
"""

from __future__ import annotations

KNOWLEDGE_BASE = {
    "mathematics": {
        "keywords": ["math", "calculus", "algebra", "geometry", "trigonometry", "discrete"],
        "strategies": [
            "Work through problem sets daily in small doses rather than cramming before tests; "
            "mathematics skill is built by repetition, not re-reading notes.",
            "Redo questions you got wrong from scratch, without looking at the worked solution "
            "first, to confirm the method - not just the answer - has been understood.",
            "Keep a single 'formula and method' sheet per topic, written in your own words, and "
            "review it before attempting new problem sets.",
            "Form or join a small study group to work through past papers together; explaining a "
            "method to a peer is one of the fastest ways to find gaps in your own understanding.",
        ],
        "resources": [
            "Khan Academy - structured, free video lessons with practice exercises per topic",
            "Paul's Online Math Notes (tutorial.math.lamar.edu) - clear worked examples",
            "Past departmental exam papers from your course's resource centre or library",
            "Your course's assigned textbook end-of-chapter problem sets",
        ],
    },
    "statistics": {
        "keywords": ["statistic", "probability", "data analysis", "econometric"],
        "strategies": [
            "Practise translating word problems into the correct distribution or test before "
            "touching a calculator - misidentifying the method is the most common error.",
            "Re-derive key formulas (variance, standard error, confidence intervals) by hand at "
            "least once so they stop feeling like magic.",
            "Use a spreadsheet or Python to recompute textbook examples and confirm you get the "
            "same answer; this catches silent misunderstandings quickly.",
        ],
        "resources": [
            "Khan Academy Statistics and Probability",
            "StatQuest (YouTube) for intuitive explanations of statistical concepts",
            "Your department's statistical software lab sheets, redone independently",
        ],
    },
    "programming": {
        "keywords": [
            "programming", "computer science", "software", "data structure", "algorithm",
            "web development", "mobile development", "java", "python programming",
        ],
        "strategies": [
            "Type out and run every example from lectures yourself; reading code is not the "
            "same skill as writing it under exam or lab conditions.",
            "Build one small project per topic (e.g. a sorting visualiser after a sorting-"
            "algorithms unit) - applied practice closes gaps that theory alone does not.",
            "When stuck, explain the problem out loud, line by line ('rubber duck debugging'), "
            "before searching for help.",
            "Keep a short log of every bug you fix and why it happened; patterns repeat.",
        ],
        "resources": [
            "freeCodeCamp and The Odin Project for structured, project-based practice",
            "Official language documentation (docs.python.org, developer.mozilla.org, etc.)",
            "LeetCode or HackerRank 'easy' problems for algorithm and data-structure drills",
        ],
    },
    "networking_it": {
        "keywords": ["network", "cisco", "systems administration", "operating system", "database"],
        "strategies": [
            "Set up a small virtual lab (free tools such as VirtualBox/GNS3) and physically "
            "reproduce each configuration from your notes rather than only reading about it.",
            "Draw the network/system diagram from memory after each topic, then check it "
            "against your notes to find the gaps.",
        ],
        "resources": [
            "Official vendor documentation and free certification study guides (e.g. Cisco "
            "Networking Academy materials) relevant to your syllabus",
            "Professor Messer's free study videos for networking fundamentals",
        ],
    },
    "physics": {
        "keywords": ["physics", "mechanics", "electromagnetism", "thermodynamics"],
        "strategies": [
            "Draw a diagram and list known/unknown quantities for every problem before writing "
            "any equation - most errors come from skipping this step, not from the maths itself.",
            "Revisit derivations rather than memorising final formulas; physics exams often "
            "reward understanding why a formula holds, not just recalling it.",
        ],
        "resources": [
            "Khan Academy Physics and The Feynman Lectures on Physics (free online)",
            "Past practical/lab reports, reviewed for the reasoning behind each result",
        ],
    },
    "chemistry": {
        "keywords": ["chemistry", "organic chem", "biochemistry"],
        "strategies": [
            "Build your own reaction-mechanism flashcards rather than relying on recognition; "
            "being able to draw a mechanism from a blank page is the real test.",
            "Balance and re-derive equations by hand repeatedly instead of memorising outcomes.",
        ],
        "resources": [
            "Khan Academy Chemistry",
            "Your course's practical manual, reviewed topic-by-topic after lectures",
        ],
    },
    "biology": {
        "keywords": ["biology", "anatomy", "physiology", "ecology", "microbiology", "botany", "zoology"],
        "strategies": [
            "Use concept maps linking structures to functions rather than isolated memorisation; "
            "biology marks usually reward the ability to connect mechanisms, not list facts.",
            "Test recall actively with self-made flashcards or past-paper short-answer questions.",
        ],
        "resources": [
            "Khan Academy Biology, Amoeba Sisters (YouTube) for concept overviews",
            "Past practical and dissection/observation notes, reviewed and re-labelled from memory",
        ],
    },
    "business_finance": {
        "keywords": [
            "accounting", "finance", "economics", "business", "management", "marketing",
            "entrepreneurship",
        ],
        "strategies": [
            "Re-work case studies from scratch, writing your own recommendation before checking "
            "the model answer, since these courses usually examine applied judgement.",
            "Build a one-page summary per topic linking core formulas or frameworks to a real "
            "worked example from class.",
        ],
        "resources": [
            "Investopedia for clear explanations of core finance and accounting terms",
            "Your course's case-study pack, reworked independently before tutorials",
        ],
    },
    "communication": {
        "keywords": ["english", "communication", "writing", "literature", "linguistics"],
        "strategies": [
            "Rewrite one of your own past essays using feedback already given, rather than only "
            "reading the comments; applying feedback is what improves the next mark.",
            "Read a model high-scoring answer or published article in the same genre you are "
            "being assessed in, and note its structure before your next assignment.",
        ],
        "resources": [
            "Your institution's writing/communication centre, if one exists",
            "Purdue OWL (Online Writing Lab) for structure and referencing guidance",
        ],
    },
    "law": {
        "keywords": ["law", "legal", "jurisprudence", "constitution"],
        "strategies": [
            "Practise the IRAC method (Issue, Rule, Application, Conclusion) on past problem "
            "questions under timed conditions, since structure is usually marked explicitly.",
            "Keep a running case-brief summary per topic in your own words rather than copying "
            "textbook summaries verbatim.",
        ],
        "resources": [
            "Past exam problem questions from your faculty's resource centre",
            "Official statute/constitution text, cross-referenced with your lecture notes",
        ],
    },
    "generic": {
        "keywords": [],
        "strategies": [
            "Identify the specific topic(s) within this subject where marks were lost, rather "
            "than treating the whole subject as uniformly weak, and target revision there first.",
            "Attend the lecturer's or teaching assistant's consultation hours with two or three "
            "specific questions prepared in advance.",
            "Form a small study group with classmates who are doing well in this subject and "
            "agree to walk each other through one topic per week.",
            "Review and redo past assessed work (CATs, assignments, past exams) under timed "
            "conditions to practise under the same pressure as the real assessment.",
        ],
        "resources": [
            "Your course's official reading list and lecture notes, reviewed topic-by-topic",
            "Past CATs, assignments and exam papers for this unit, if available from your department",
            "Your institution's academic support or peer-tutoring programme, if available",
        ],
    },
}

_CATEGORY_ORDER = [c for c in KNOWLEDGE_BASE if c != "generic"]


def match_category(unit_name: str) -> str:
    name = unit_name.lower()
    for category in _CATEGORY_ORDER:
        for kw in KNOWLEDGE_BASE[category]["keywords"]:
            if kw in name:
                return category
    return "generic"


def generate_subject_recommendation(weak_entry: dict) -> dict:
    category = match_category(weak_entry["unit_name"])
    kb = KNOWLEDGE_BASE[category]
    return {
        "unit_name": weak_entry["unit_name"],
        "average": weak_entry["average"],
        "why_flagged": weak_entry["reasons"],
        "matched_category": category if category != "generic" else None,
        "strategies": kb["strategies"],
        "resources": kb["resources"],
    }


def generate_improvement_plan(
    weak_recommendations: list[dict],
    trend: dict,
    risk: dict,
    strong_subjects: list[dict],
) -> dict:
    """
    Assemble the individual subject recommendations into one prioritised,
    narrative improvement plan, the way an advisor would summarise a
    one-on-one meeting: what matters most first, then supporting habits.
    """
    priorities = []

    if weak_recommendations:
        worst = weak_recommendations[0]
        priorities.append(
            f"Start with {worst['unit_name']} ({worst['average']:.1f}%) - it is your lowest-"
            f"scoring subject, and improvement here will do the most to lift your overall average."
        )
        if len(weak_recommendations) > 1:
            others = ", ".join(r["unit_name"] for r in weak_recommendations[1:])
            priorities.append(
                f"Once a routine is in place for {worst['unit_name']}, extend the same approach "
                f"to {others}."
            )
    else:
        priorities.append(
            "No subject currently meets the criteria for a 'weak' flag - the priority now is "
            "maintaining consistency rather than remediation."
        )

    if len(weak_recommendations) >= 3:
        priorities.append(
            "With several subjects needing attention at once, build a written weekly timetable "
            "that allocates fixed study blocks to each rather than studying reactively, which is "
            "usually what turns a recoverable gap into a widening one."
        )

    if strong_subjects:
        best = strong_subjects[0]
        priorities.append(
            f"You are already strong in {best['unit_name']} ({best['average']:.1f}%) - notice "
            f"what study habits are working there, and deliberately transfer them to your "
            f"weaker subjects rather than assuming different subjects need entirely different "
            f"approaches."
        )

    if trend.get("label") == "declining":
        priorities.append(
            "Because your overall trend is declining, it is worth checking for a non-academic "
            "cause (workload, health, personal circumstances) alongside the subject-specific "
            "steps above - a study-habit fix alone may not address the real driver."
        )

    return {
        "headline": risk["status"],
        "headline_reasons": risk["reasons"],
        "priorities": priorities,
        "subject_recommendations": weak_recommendations,
    }
