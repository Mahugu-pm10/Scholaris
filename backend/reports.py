"""
backend/reports.py

Generates a downloadable PDF "Academic Performance Report" from a student's
computed analysis context. Built with ReportLab's Platypus layer so the
report reflows properly (tables, wrapped paragraphs) rather than being
drawn at fixed pixel coordinates.
"""

from __future__ import annotations

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

INK = colors.HexColor("#1C2541")
GOLD = colors.HexColor("#B8862E")
GARNET = colors.HexColor("#8C3547")
FOREST = colors.HexColor("#3F6B4F")
LINE = colors.HexColor("#DADDE6")


def _styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ScholarisTitle", fontSize=20, leading=24, textColor=INK, spaceAfter=4))
    styles.add(ParagraphStyle(name="ScholarisSubtitle", fontSize=10, textColor=colors.grey, spaceAfter=14))
    styles.add(ParagraphStyle(name="SectionHeading", fontSize=13, leading=16, textColor=INK, spaceBefore=14, spaceAfter=6))
    styles.add(ParagraphStyle(name="BodyText2", fontSize=9.5, leading=14, textColor=colors.HexColor("#2A2A2A")))
    return styles


def generate_pdf_report(student: dict, ctx: dict) -> io.BytesIO:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=18 * mm, bottomMargin=16 * mm, leftMargin=18 * mm, rightMargin=18 * mm,
        title=f"Academic Performance Report - {student['full_name']}",
    )
    styles = _styles()
    story = []

    story.append(Paragraph("Scholaris", styles["ScholarisTitle"]))
    story.append(Paragraph(
        f"AI Academic Advisory Agent &nbsp;|&nbsp; Report generated "
        f"{datetime.now().strftime('%d %B %Y, %H:%M')}", styles["ScholarisSubtitle"],
    ))

    info_table = Table(
        [
            ["Student", student["full_name"], "Registration No.", student["registration_number"]],
            ["Course", student["course"], "Year of Study", str(student["year_of_study"])],
        ],
        colWidths=[28 * mm, 62 * mm, 32 * mm, 48 * mm],
    )
    info_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.grey),
        ("TEXTCOLOR", (2, 0), (2, -1), colors.grey),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
        ("FONTNAME", (3, 0), (3, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, LINE),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 10))

    if not ctx.get("has_results"):
        story.append(Paragraph("No academic results have been recorded yet.", styles["BodyText2"]))
        doc.build(story)
        buf.seek(0)
        return buf

    story.append(Paragraph("Overall Standing", styles["SectionHeading"]))
    summary_rows = [
        ["Overall average", f"{ctx['overall_avg']:.1f}%"],
        ["Classification", ctx["classification"]],
        ["Advisory status", ctx["risk"]["status"]],
        ["Trend across semesters", ctx["trend"]["message"]],
    ]
    summary_table = Table(summary_rows, colWidths=[45 * mm, 125 * mm])
    summary_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.3, LINE),
    ]))
    story.append(summary_table)

    story.append(Paragraph("Semester-by-Semester Performance", styles["SectionHeading"]))
    sem_rows = [["Semester", "Average", "Units"]]
    for s in ctx["semesters"]:
        sem_rows.append([s["label"], f"{s['average']:.1f}%" if s["average"] is not None else "-", str(s["unit_count"])])
    sem_table = Table(sem_rows, colWidths=[70 * mm, 40 * mm, 60 * mm])
    sem_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F7FB")]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(sem_table)

    story.append(Paragraph("Subject Breakdown", styles["SectionHeading"]))
    subj_rows = [["Unit", "Average", "Trend", "Flag"]]
    weak_names = {w["unit_name"] for w in ctx["classified"]["weak"]}
    strong_names = {s["unit_name"] for s in ctx["classified"]["strong"]}
    for s in ctx["subjects"]:
        flag = "Weak" if s["unit_name"] in weak_names else "Strong" if s["unit_name"] in strong_names else "-"
        subj_rows.append([s["unit_name"], f"{s['average']:.1f}%", s["trend"].replace("_", " "), flag])
    subj_table = Table(subj_rows, colWidths=[75 * mm, 25 * mm, 35 * mm, 35 * mm])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]
    for i, row_ in enumerate(subj_rows[1:], start=1):
        if row_[3] == "Weak":
            style_cmds.append(("TEXTCOLOR", (3, i), (3, i), GARNET))
        elif row_[3] == "Strong":
            style_cmds.append(("TEXTCOLOR", (3, i), (3, i), FOREST))
    subj_table.setStyle(TableStyle(style_cmds))
    story.append(subj_table)

    if ctx["prediction"]["status"] == "ok":
        story.append(Paragraph("Forecast", styles["SectionHeading"]))
        story.append(Paragraph(ctx["prediction"]["explanation"], styles["BodyText2"]))

    story.append(Paragraph("Improvement Plan", styles["SectionHeading"]))
    story.append(Paragraph(f"Headline: {ctx['plan']['headline']} - " + "; ".join(ctx["plan"]["headline_reasons"]) + ".", styles["BodyText2"]))
    story.append(Spacer(1, 4))
    story.append(ListFlowable(
        [ListItem(Paragraph(p, styles["BodyText2"])) for p in ctx["plan"]["priorities"]],
        bulletType="bullet", start="circle",
    ))

    if ctx["classified"]["weak"]:
        story.append(Paragraph("Subject-Specific Recommendations", styles["SectionHeading"]))
        for rec in ctx["subject_recommendations"].values():
            story.append(Paragraph(f"<b>{rec['unit_name']}</b> ({rec['average']:.1f}%)", styles["BodyText2"]))
            story.append(ListFlowable(
                [ListItem(Paragraph(s, styles["BodyText2"])) for s in rec["strategies"][:3]],
                bulletType="bullet", start="circle",
            ))
            story.append(Spacer(1, 4))

    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "This report is generated from a rule-based analysis of the student's own recorded "
        "results. Forecasts are statistical estimates based on historical pattern and are not "
        "guaranteed outcomes.", ParagraphStyle(name="Disclaimer", fontSize=8, textColor=colors.grey),
    ))

    doc.build(story)
    buf.seek(0)
    return buf
