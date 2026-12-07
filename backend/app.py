"""
backend/app.py

Flask application factory and routes for Scholaris - AI Academic Advisory
Agent. Server-rendered pages (Jinja2) handle navigation and forms; a small
JSON API (/api/...) powers the dashboard charts and the advisor chat widget
without a full page reload.
"""

from __future__ import annotations

import io
from functools import wraps

from flask import Flask, flash, g, jsonify, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import database
from .config import Config
from .engine import analysis, chatbot, predictor, recommendations


def create_app():
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static",
    )
    app.config.from_object(Config)
    database.init_app(app)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.student is None:
                flash("Please log in to continue.", "error")
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

    @app.before_request
    def load_logged_in_student():
        student_id = session.get("student_id")
        g.student = None
        if student_id is not None:
            db = database.get_db()
            g.student = db.execute(
                "SELECT * FROM students WHERE id = ?", (student_id,)
            ).fetchone()

    @app.context_processor
    def inject_globals():
        return {"current_student": g.get("student")}

    def fetch_results(student_id):
        db = database.get_db()
        rows = db.execute(
            "SELECT * FROM results WHERE student_id = ? ORDER BY academic_year, semester, unit_name",
            (student_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def build_context(student_row) -> dict:
        """
        Assemble the single analysis bundle every page (dashboard, chat,
        report) reads from, so the reasoning is computed in exactly one
        place and every surface of the app stays consistent with the
        others.
        """
        results = fetch_results(student_row["id"])
        if not results:
            return {"has_results": False, "student": dict(student_row)}

        semesters = analysis.semester_summary(results)
        subjects = analysis.subject_stats(results)
        overall = analysis.overall_average(results)
        classification = analysis.classify_grade(overall)
        classified = analysis.classify_subjects(subjects, overall)
        trend = analysis.detect_overall_trend(semesters)
        risk = analysis.overall_risk_level(overall, len(classified["weak"]), trend.get("label"))
        prediction = predictor.predict_next_semester(semesters, len(classified["weak"]))

        subject_recommendations = {
            w["unit_name"]: recommendations.generate_subject_recommendation(w)
            for w in classified["weak"]
        }
        plan = recommendations.generate_improvement_plan(
            list(subject_recommendations.values()), trend, risk, classified["strong"]
        )
        subject_predictions = {}
        for s in subjects:
            p = predictor.predict_subject(s)
            if p:
                subject_predictions[s["unit_name"]] = p

        return {
            "has_results": True,
            "student": dict(student_row),
            "results": results,
            "semesters": semesters,
            "subjects": subjects,
            "overall_avg": overall,
            "classification": classification,
            "classified": classified,
            "trend": trend,
            "risk": risk,
            "prediction": prediction,
            "subject_recommendations": subject_recommendations,
            "subject_predictions": subject_predictions,
            "plan": plan,
        }

    # ------------------------------------------------------------------ #
    # Public pages
    # ------------------------------------------------------------------ #
    @app.route("/")
    def landing():
        if g.student is not None:
            return redirect(url_for("dashboard"))
        return render_template("landing.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.student is not None:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            registration_number = request.form.get("registration_number", "").strip()
            course = request.form.get("course", "").strip()
            year_of_study = request.form.get("year_of_study", "").strip()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")

            errors = []
            if len(full_name) < 2:
                errors.append("Please enter your full name.")
            if len(registration_number) < 3:
                errors.append("Please enter a valid registration number.")
            if not course:
                errors.append("Please enter your course.")
            if not year_of_study.isdigit() or not (1 <= int(year_of_study) <= 8):
                errors.append("Year of study must be a number between 1 and 8.")
            if len(password) < 4:
                errors.append("Password must be at least 4 characters.")
            if password != confirm:
                errors.append("Passwords do not match.")

            if not errors:
                db = database.get_db()
                existing = db.execute(
                    "SELECT id FROM students WHERE registration_number = ?",
                    (registration_number,),
                ).fetchone()
                if existing:
                    errors.append(
                        f"Registration number '{registration_number}' is already registered. "
                        f"Please log in instead."
                    )

            if errors:
                for e in errors:
                    flash(e, "error")
                return render_template("register.html", form=request.form)

            db = database.get_db()
            cur = db.execute(
                "INSERT INTO students (full_name, registration_number, course, year_of_study, "
                "password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    full_name, registration_number, course, int(year_of_study),
                    generate_password_hash(password), database.now_iso(),
                ),
            )
            db.commit()
            session.clear()
            session["student_id"] = cur.lastrowid
            flash(f"Welcome, {full_name}. Let's add your first semester's results.", "success")
            return redirect(url_for("marks"))

        return render_template("register.html", form={})

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.student is not None:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            registration_number = request.form.get("registration_number", "").strip()
            password = request.form.get("password", "")
            db = database.get_db()
            student = db.execute(
                "SELECT * FROM students WHERE registration_number = ?", (registration_number,)
            ).fetchone()

            if student is None or not check_password_hash(student["password_hash"], password):
                flash("Incorrect registration number or password.", "error")
                return render_template("login.html", registration_number=registration_number)

            session.clear()
            session["student_id"] = student["id"]
            return redirect(url_for("dashboard"))

        return render_template("login.html", registration_number="")

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("landing"))

    @app.route("/demo-login/<path:registration_number>")
    def demo_login(registration_number):
        """Convenience one-click login for the three seeded demo accounts."""
        db = database.get_db()
        student = db.execute(
            "SELECT * FROM students WHERE registration_number = ?", (registration_number,)
        ).fetchone()
        if student is None:
            flash("Demo account not found.", "error")
            return redirect(url_for("landing"))
        session.clear()
        session["student_id"] = student["id"]
        return redirect(url_for("dashboard"))

    # ------------------------------------------------------------------ #
    # Authenticated pages
    # ------------------------------------------------------------------ #
    @app.route("/dashboard")
    @login_required
    def dashboard():
        ctx = build_context(g.student)
        return render_template("dashboard.html", ctx=ctx)

    @app.route("/marks", methods=["GET", "POST"])
    @login_required
    def marks():
        if request.method == "POST":
            academic_year = request.form.get("academic_year", "")
            semester = request.form.get("semester", "")
            unit_names = request.form.getlist("unit_name[]")
            scores = request.form.getlist("score[]")

            errors = []
            if not academic_year.isdigit() or not (1 <= int(academic_year) <= 8):
                errors.append("Academic year must be a number between 1 and 8.")
            if semester not in ("1", "2", "3"):
                errors.append("Semester must be 1, 2 or 3.")

            cleaned = []
            for name, score in zip(unit_names, scores):
                name = name.strip()
                if not name and not score.strip():
                    continue  # blank trailing row from the dynamic form, ignore
                if not name:
                    errors.append("Every unit row needs a subject name.")
                    continue
                try:
                    score_val = float(score)
                except ValueError:
                    errors.append(f"'{score}' is not a valid score for {name}.")
                    continue
                if not (0 <= score_val <= 100):
                    errors.append(f"Score for {name} must be between 0 and 100 (got {score_val}).")
                    continue
                cleaned.append((name, score_val))

            if not cleaned and not errors:
                errors.append("Add at least one unit with a score before saving.")

            if errors:
                for e in errors:
                    flash(e, "error")
            else:
                db = database.get_db()
                for name, score_val in cleaned:
                    db.execute(
                        "INSERT INTO results (student_id, academic_year, semester, unit_name, "
                        "score, credit_hours, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                        (g.student["id"], int(academic_year), int(semester), name, score_val, database.now_iso()),
                    )
                db.commit()
                flash(f"Saved {len(cleaned)} result(s) for Year {academic_year}, Semester {semester}.", "success")
                return redirect(url_for("dashboard"))

        results = fetch_results(g.student["id"])
        semesters = analysis.semester_summary(results) if results else []
        return render_template("marks.html", semesters=semesters, form=request.form)

    @app.route("/marks/delete/<int:result_id>", methods=["POST"])
    @login_required
    def delete_mark(result_id):
        db = database.get_db()
        db.execute(
            "DELETE FROM results WHERE id = ? AND student_id = ?", (result_id, g.student["id"])
        )
        db.commit()
        flash("Result deleted.", "success")
        return redirect(url_for("marks"))

    @app.route("/advisor")
    @login_required
    def advisor():
        db = database.get_db()
        history = db.execute(
            "SELECT * FROM chat_messages WHERE student_id = ? ORDER BY id", (g.student["id"],)
        ).fetchall()
        ctx = build_context(g.student)
        suggestions = chatbot.starter_suggestions(ctx)
        return render_template("advisor.html", history=history, suggestions=suggestions)

    @app.route("/report.pdf")
    @login_required
    def report_pdf():
        from .reports import generate_pdf_report

        ctx = build_context(g.student)
        buf = generate_pdf_report(dict(g.student), ctx)
        filename = f"Scholaris_Report_{g.student['registration_number'].replace('/', '-')}.pdf"
        return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=filename)

    # ------------------------------------------------------------------ #
    # JSON API (used by dashboard charts and the advisor chat widget)
    # ------------------------------------------------------------------ #
    @app.route("/api/chat", methods=["POST"])
    @login_required
    def api_chat():
        payload = request.get_json(silent=True) or {}
        message = (payload.get("message") or "").strip()
        if not message:
            return jsonify({"error": "Empty message."}), 400
        if len(message) > 500:
            return jsonify({"error": "Message is too long (500 characters max)."}), 400

        ctx = build_context(g.student)
        result = chatbot.answer(message, ctx)

        db = database.get_db()
        db.execute(
            "INSERT INTO chat_messages (student_id, sender, message, created_at) VALUES (?, 'student', ?, ?)",
            (g.student["id"], message, database.now_iso()),
        )
        db.execute(
            "INSERT INTO chat_messages (student_id, sender, message, created_at) VALUES (?, 'advisor', ?, ?)",
            (g.student["id"], result["reply"], database.now_iso()),
        )
        db.commit()
        return jsonify(result)

    @app.route("/api/context")
    @login_required
    def api_context():
        ctx = build_context(g.student)
        if not ctx["has_results"]:
            return jsonify({"has_results": False})
        return jsonify(
            {
                "has_results": True,
                "overall_avg": ctx["overall_avg"],
                "classification": ctx["classification"],
                "risk": ctx["risk"],
                "trend": ctx["trend"],
                "semesters": [{"label": s["label"], "average": s["average"]} for s in ctx["semesters"]],
                "subjects": [
                    {"unit_name": s["unit_name"], "average": s["average"], "trend": s["trend"]}
                    for s in ctx["subjects"]
                ],
                "prediction": ctx["prediction"],
            }
        )

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500, message="Something went wrong on our end."), 500

    return app
