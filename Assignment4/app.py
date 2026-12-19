"""Phase 3 Flask dashboard for the Job Market Skills Analyzer."""

import csv
import io
import json
import logging
import os
import secrets
import uuid
from datetime import date
from pathlib import Path

import requests
from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

if __package__:
    from . import analyzer, industries, parser, scraper, storage
else:
    import analyzer
    import industries
    import parser
    import scraper
    import storage


APP_DIRECTORY = Path(__file__).resolve().parent
DATA_DIRECTORY = APP_DIRECTORY / "data"
SYNONYMS_PATH = DATA_DIRECTORY / "synonyms.json"
FALLBACK_PATH = DATA_DIRECTORY / "fallback_jobs.csv"
SNAPSHOTS_PATH = DATA_DIRECTORY / "snapshots.csv"
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
MAX_CONTENT_LENGTH = 5 * 1024 * 1024
MAX_EXPORT_REPORTS = 100
DEFAULT_LOCATION = "Honolulu, HI"
DEMO_JOB_TITLE = "Data Analyst"
DEMO_RESUME_TEXT = "Python pandas SQL Excel Tableau"
CHART_COLORS = ["#2457a7", "#20a37a", "#e36b5d", "#8b6cc1", "#d69e2e"]

LOGGER = logging.getLogger(__name__)
app = Flask(
    __name__,
    template_folder=str(APP_DIRECTORY / "templates"),
    static_folder=str(APP_DIRECTORY / "static"),
)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

with SYNONYMS_PATH.open("r", encoding="utf-8") as synonyms_file:
    SKILL_LIBRARY_DATA = json.load(synonyms_file)

# Reports are process-local and intentionally expire when the app restarts.
EXPORT_REPORTS: dict[str, dict] = {}


def _is_allowed_file(filename: str) -> bool:
    """Check the extension after sanitizing the submitted filename."""
    sanitized_filename = secure_filename(filename)
    extension = Path(sanitized_filename).suffix.lstrip(".").casefold()
    return bool(extension and extension in ALLOWED_EXTENSIONS)


def _fetch_job_postings(job_title: str, location: str) -> tuple[list[dict], str]:
    """Use live sources when available, otherwise load cached matching listings."""
    live_postings = []
    failed_sources = []

    for source_name, fetch in (
        ("USAJOBS", lambda: scraper.fetch_usajobs(job_title, location=location)),
        ("State of Hawaii", lambda: scraper.scrape_hawaii_jobs(job_title)),
    ):
        try:
            postings = fetch()
        except (OSError, requests.exceptions.RequestException) as exc:
            LOGGER.warning("%s job search failed: %s", source_name, exc)
            failed_sources.append(source_name)
            continue
        # Scrapers may return cached rows themselves; use one explicit fallback
        # below instead of mixing those rows with live results.
        live_postings.extend(
            posting
            for posting in postings
            if posting.get("source") != scraper.FALLBACK_SOURCE
        )

    if live_postings:
        if failed_sources:
            notice = (
                "Some live job sources were unavailable; results use the "
                "postings retrieved from the remaining source."
            )
            flash(notice, "warning")
        else:
            notice = ""
        return live_postings, notice

    cached_postings = scraper.load_fallback_jobs(
        job_title, fallback_path=str(FALLBACK_PATH)
    )
    if cached_postings:
        notice = (
            "Live listings were unavailable or empty; cached fallback data is "
            "being used."
        )
    else:
        notice = "No live or cached postings were found for this job title."
    flash(notice, "warning")
    return cached_postings, notice


def _remember_gap_report(
    job_title: str, matched_skills: list[dict], missing_skills: list[dict]
) -> str:
    """Store an exportable gap report under an unguessable, bounded run ID."""
    rows = [
        {"status": "Matched", **skill}
        for skill in matched_skills
    ] + [
        {"status": "Missing", **skill}
        for skill in missing_skills
    ]
    rows.sort(
        key=lambda row: (-float(row["weight_pct"]), row["skill"].casefold())
    )

    run_id = uuid.uuid4().hex
    EXPORT_REPORTS[run_id] = {"job_title": job_title, "rows": rows}
    # Keep process-local exports bounded; oldest reports expire first.
    while len(EXPORT_REPORTS) > MAX_EXPORT_REPORTS:
        oldest_run_id = next(iter(EXPORT_REPORTS))
        del EXPORT_REPORTS[oldest_run_id]
    return run_id


def _render_analysis(
    job_title: str,
    location: str,
    job_postings: list[dict],
    resume_text: str,
    source_notice: str,
    demo: bool = False,
):
    """Run both phase pipelines and render their dashboard-ready results."""
    industry_label, synonym_map = industries.select_skill_library(
        job_title, SKILL_LIBRARY_DATA
    )
    user_skills = parser.normalize_skills(resume_text, synonym_map)
    # Aggregate weights drive overall readiness; the same helper scores each
    # posting independently for the ranked recommendations.
    market_weights = analyzer.compute_market_weights(job_postings, synonym_map)
    readiness = analyzer.calculate_readiness(user_skills, market_weights)
    top_jobs = analyzer.rank_postings_by_readiness(
        job_postings, user_skills, synonym_map, top_n=5
    )

    if not demo and not market_weights.empty:
        storage.save_snapshot(
            job_title, market_weights, filepath=str(SNAPSHOTS_PATH)
        )
    historical_trends = storage.get_historical_trends(
        job_title, top_n=5, filepath=str(SNAPSHOTS_PATH)
    )
    trend_dates = historical_trends["dates"]
    if not demo and not market_weights.empty:
        snapshot_date = date.today().isoformat()
    elif trend_dates:
        snapshot_date = trend_dates[-1]
    else:
        snapshot_date = "No saved snapshot"

    market_rows = market_weights.to_dict(orient="records")
    matched_skills = readiness["matched_skills"]
    missing_skills = readiness["missing_skills"]
    matched_names = {item["skill"] for item in matched_skills}
    chart_rows = market_rows[:10]
    bar_chart_data = {
        "labels": [str(row["skill"]) for row in chart_rows],
        "values": [float(row["weight_pct"]) for row in chart_rows],
        "colors": [
            "#20845a" if row["skill"] in matched_names else "#d65c55"
            for row in chart_rows
        ],
    }
    history_chart_data = {
        "labels": trend_dates,
        "datasets": [
            {
                "label": skill,
                "data": [float(value) for value in values],
                "borderColor": CHART_COLORS[index % len(CHART_COLORS)],
                "backgroundColor": CHART_COLORS[index % len(CHART_COLORS)],
                "tension": 0.25,
                "fill": False,
            }
            for index, (skill, values) in enumerate(
                historical_trends["series"].items()
            )
        ],
    }
    run_id = _remember_gap_report(job_title, matched_skills, missing_skills)
    total_skills = len(matched_skills) + len(missing_skills)

    return render_template(
        "dashboard.html",
        job_title=job_title,
        location=location,
        results_loaded=True,
        industry=industry_label,
        readiness_score=readiness["readiness_score"],
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        matched_skill_count=len(matched_skills),
        total_skill_count=total_skills,
        bar_chart_data=bar_chart_data,
        history_chart_data=history_chart_data,
        top_jobs=top_jobs,
        job_count=len(job_postings),
        snapshot_date=snapshot_date,
        source_notice=source_notice,
        run_id=run_id,
        demo=demo,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    """Render the dashboard, process resume analyses, or load offline demo data."""
    if request.method == "GET":
        return render_template(
            "dashboard.html", job_title="", location=DEFAULT_LOCATION
        )

    if request.form.get("action") == "demo":
        job_postings = scraper.load_fallback_jobs(
            DEMO_JOB_TITLE, fallback_path=str(FALLBACK_PATH)
        )
        if not job_postings:
            flash("No demo postings were found in the fallback data file.", "warning")
            return render_template(
                "dashboard.html",
                job_title=DEMO_JOB_TITLE,
                location=DEFAULT_LOCATION,
            )
        source_notice = (
            "Offline demo snapshot loaded from the fallback listings and saved "
            "historical trends. A sample resume profile is used for this demo."
        )
        flash(source_notice, "info")
        return _render_analysis(
            DEMO_JOB_TITLE,
            DEFAULT_LOCATION,
            job_postings,
            DEMO_RESUME_TEXT,
            source_notice,
            demo=True,
        )

    job_title = request.form.get("job_title", "").strip()
    location = request.form.get("location", DEFAULT_LOCATION).strip() or DEFAULT_LOCATION
    if not job_title:
        flash("Enter a target job title.", "warning")
        return render_template(
            "dashboard.html", job_title=job_title, location=location
        )

    resume = request.files.get("resume")
    if resume is None or not resume.filename:
        flash("Choose a PDF, DOCX, or TXT resume to upload.", "warning")
        return render_template(
            "dashboard.html", job_title=job_title, location=location
        )

    safe_filename = secure_filename(resume.filename)
    if not safe_filename or not _is_allowed_file(safe_filename):
        flash("Upload a PDF, DOCX, or TXT resume.", "warning")
        return render_template(
            "dashboard.html", job_title=job_title, location=location
        )

    try:
        resume_text = parser.extract_resume_text(resume.stream, safe_filename)
    except (OSError, ValueError) as exc:
        LOGGER.info("Could not read uploaded resume %r: %s", safe_filename, exc)
        flash(
            "The resume could not be read. Check that the file is a valid PDF, "
            "DOCX, or TXT document.",
            "warning",
        )
        return render_template(
            "dashboard.html", job_title=job_title, location=location
        )

    job_postings, source_notice = _fetch_job_postings(job_title, location)
    return _render_analysis(
        job_title,
        location,
        job_postings,
        resume_text,
        source_notice,
    )


@app.route("/export/<run_id>")
def export_report(run_id: str):
    """Stream the matched and missing skill rows for an existing analysis."""
    report = EXPORT_REPORTS.get(run_id)
    if report is None:
        abort(404)

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["status", "skill", "weight_pct"])
    for row in report["rows"]:
        writer.writerow([row["status"], row["skill"], row["weight_pct"]])

    filename = secure_filename(
        f"{report['job_title']}_gap_report.csv"
    ) or "gap_report.csv"
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )
    return response


@app.errorhandler(RequestEntityTooLarge)
def handle_large_upload(error):
    """Flash a clear message when Flask rejects an upload over the size limit."""
    LOGGER.warning("Rejected oversized resume upload: %s", error)
    flash("The uploaded resume exceeds the 5 MB limit.", "warning")
    return redirect(url_for("index"))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    app.run(host="127.0.0.1", port=5000, debug=False)
