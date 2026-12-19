"""Flask web application for the Job Market Skills Analyzer."""

import json
import logging
from pathlib import Path

from flask import Flask, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

if __package__:
    from . import analyzer, industries, parser, scraper, storage
else:
    import analyzer
    import industries
    import parser
    import scraper
    import storage


APP_DIRECTORY = Path(__file__).resolve().parent
SYNONYMS_PATH = APP_DIRECTORY / "data" / "synonyms.json"
SNAPSHOTS_PATH = APP_DIRECTORY / "data" / "snapshots.csv"
MAX_RESUME_SIZE = 10 * 1024 * 1024

app = Flask(__name__, template_folder=str(APP_DIRECTORY / "templates"))
app.config["MAX_CONTENT_LENGTH"] = MAX_RESUME_SIZE


def run_analysis(
    job_title: str,
    resume_stream,
    filename: str,
    location: str = "Hawaii",
) -> dict:
    """Run the job collection, resume parsing, analysis, and storage pipeline."""
    job_title = job_title.strip()
    if not job_title:
        raise ValueError("Enter a job title to analyze.")
    if not filename:
        raise ValueError("Choose a resume file to upload.")

    with SYNONYMS_PATH.open("r", encoding="utf-8") as synonyms_file:
        library_data = json.load(synonyms_file)
    industry, synonym_map = industries.select_skill_library(
        job_title, library_data
    )

    resume_text = parser.extract_resume_text(resume_stream, filename)
    user_skills = parser.normalize_skills(resume_text, synonym_map)

    # Collect from both configured sources before calculating market demand.
    job_postings = scraper.fetch_usajobs(job_title, location=location)
    job_postings.extend(scraper.scrape_hawaii_jobs(job_title))

    if not job_postings:
        raise RuntimeError(
            f"No job postings found for {job_title!r}; "
            "check the network, search terms, and fallback fixture."
        )

    market_weights = analyzer.compute_market_weights(job_postings, synonym_map)
    # Keep the overall skills score and per-posting recommendations consistent.
    readiness = analyzer.calculate_readiness(user_skills, market_weights)
    top_jobs = analyzer.rank_postings_by_readiness(
        job_postings, user_skills, synonym_map, top_n=5
    )
    storage.save_snapshot(
        job_title, market_weights, filepath=str(SNAPSHOTS_PATH)
    )
    historical_trends = storage.get_historical_trends(
        job_title, filepath=str(SNAPSHOTS_PATH)
    )

    return {
        "job_postings": job_postings,
        "industry": industry,
        "user_skills": user_skills,
        "market_weights": market_weights,
        "readiness": readiness,
        "top_jobs": top_jobs,
        "historical_trends": historical_trends,
    }


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template("index.html")

    job_title = request.form.get("job_title", "").strip()
    location = request.form.get("location", "Hawaii").strip() or "Hawaii"
    resume = request.files.get("resume")

    if resume is None or not resume.filename:
        return render_template(
            "index.html",
            error="Choose a PDF, DOCX, or TXT resume to upload.",
            job_title=job_title,
            location=location,
        ), 400

    try:
        report = run_analysis(
            job_title=job_title,
            resume_stream=resume.stream,
            filename=resume.filename,
            location=location,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        return render_template(
            "index.html",
            error=str(exc),
            job_title=job_title,
            location=location,
        ), 503 if isinstance(exc, RuntimeError) else 400

    historical_trends = report["historical_trends"]
    trend_skills = list(historical_trends["series"])
    trend_rows = [
        {
            "date": date,
            "values": [
                historical_trends["series"][skill][index]
                for skill in trend_skills
            ],
        }
        for index, date in enumerate(historical_trends["dates"])
    ]
    return render_template(
        "index.html",
        job_title=job_title,
        location=location,
        readiness=report["readiness"],
        industry=report["industry"],
        user_skills=sorted(report["user_skills"]),
        market_rows=report["market_weights"].to_dict(orient="records"),
        trend_skills=trend_skills,
        trend_rows=trend_rows,
        job_postings=report["job_postings"],
        top_jobs=report["top_jobs"],
    )


@app.errorhandler(RequestEntityTooLarge)
def handle_large_upload(_error):
    return render_template(
        "index.html",
        error="The uploaded resume is too large. Maximum size is 10 MB.",
    ), 413


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    app.run(host="127.0.0.1", port=5000, debug=False)
