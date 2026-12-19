"""Job listing fetchers for USAJOBS and State of Hawaii listings."""

import csv
import logging
import os
import time
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv


load_dotenv(dotenv_path=Path(__file__).resolve().with_name(".env"))

LOGGER = logging.getLogger(__name__)
USAJOBS_API_URL = "https://data.usajobs.gov/api/search"
HAWAII_JOBS_URL = "https://www.governmentjobs.com/careers/hawaii"
FALLBACK_SOURCE = "Cached fallback"

# Update these selectors after confirming the State of Hawaii listings page DOM.
HAWAII_LISTING_SELECTOR = "div.job-listing"
HAWAII_TITLE_SELECTOR = "a.job-title"
HAWAII_ORGANIZATION_SELECTOR = ".job-organization"
HAWAII_LOCATION_SELECTOR = ".job-location"
HAWAII_DESCRIPTION_SELECTOR = ".job-description"
HAWAII_DATE_SELECTOR = ".job-date"


def _text(value: Any) -> str:
    """Return a trimmed string for optional API or HTML values."""
    if value is None:
        return ""
    return str(value).strip()


def _description_text(value: Any) -> str:
    """Extract readable text from USAJOBS description fields."""
    if isinstance(value, str):
        soup = BeautifulSoup(value, "html.parser")
        # Mark block boundaries but keep inline tags joined (e.g. "Microsoft Excel").
        for block in soup.find_all(
            ["br", "h1", "h2", "h3", "li", "p"]
        ):
            block.insert_before(" | ")
        return soup.get_text(" ", strip=True)
    if isinstance(value, (list, tuple)):
        return " ".join(
            text for text in (_description_text(item) for item in value) if text
        )
    if isinstance(value, dict):
        return " ".join(
            text
            for text in (_description_text(item) for item in value.values())
            if text
        )
    return ""


def _job_description(descriptor: dict, details: dict) -> str:
    """Combine the USAJOBS sections most likely to contain skill requirements."""
    sections = [
        _description_text(descriptor.get("QualificationSummary")),
        _description_text(descriptor.get("PositionFormattedDescription")),
    ]
    # The API splits posting content among several details fields.
    fields = (
        "JobSummary",
        "MajorDuties",
        "Requirements",
        "Qualifications",
        "QualificationRequirements",
    )
    for field in fields:
        text = _description_text(details.get(field))
        if text and text not in sections:
            sections.append(text)
    return " ".join(section for section in sections if section)


def load_fallback_jobs(
    job_title: str, fallback_path: str = "data/fallback_jobs.csv"
) -> list[dict]:
    """Load cached postings whose titles contain the requested search text."""
    path = Path(fallback_path)
    if not path.is_absolute() and not path.exists():
        module_relative_path = Path(__file__).resolve().parent / fallback_path
        if module_relative_path.exists():
            path = module_relative_path
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            rows = csv.DictReader(csv_file)
            jobs = []
            for row in rows:
                title = _text(row.get("title"))
                if not title:
                    continue
                if job_title.strip().casefold() not in title.casefold():
                    continue
                jobs.append(
                    {
                        "title": title,
                        "organization": _text(row.get("organization")),
                        "location": _text(row.get("location")),
                        "description": _text(row.get("description")),
                        "date_posted": _text(row.get("date_posted")),
                        "source": FALLBACK_SOURCE,
                    }
                )
            return jobs
    except OSError as exc:
        LOGGER.warning("Could not read fallback jobs from %s: %s", path, exc)
        return []


def fetch_usajobs(
    job_title: str, location: str = "Hawaii", limit: int = 50
) -> list[dict]:
    """Fetch and normalize matching postings from the official USAJOBS API."""
    api_key = os.getenv("USAJOBS_API_KEY")
    user_agent = os.getenv("USAJOBS_USER_AGENT")
    if not api_key or not user_agent:
        LOGGER.warning("USAJOBS_API_KEY and USAJOBS_USER_AGENT must be configured")
        return load_fallback_jobs(job_title)

    headers = {
        "Host": "data.usajobs.gov",
        "User-Agent": user_agent,
        "Authorization-Key": api_key,
    }
    params = {
        "Keyword": job_title,
        "LocationName": location,
        "ResultsPerPage": max(1, min(limit, 500)),
    }

    try:
        response = requests.get(
            USAJOBS_API_URL, headers=headers, params=params, timeout=15
        )
        response.raise_for_status()
        payload = response.json()
    except requests.exceptions.RequestException as exc:
        LOGGER.warning("USAJOBS request failed: %s", exc)
        return load_fallback_jobs(job_title)
    except ValueError as exc:
        LOGGER.warning("USAJOBS returned invalid JSON: %s", exc)
        return load_fallback_jobs(job_title)

    try:
        items = payload["SearchResult"]["SearchResultItems"]
    except (KeyError, TypeError):
        LOGGER.warning("USAJOBS response did not contain search results")
        return load_fallback_jobs(job_title)
    if not isinstance(items, list):
        LOGGER.warning("USAJOBS response search results were not a list")
        return load_fallback_jobs(job_title)

    jobs = []
    for item in items:
        if not isinstance(item, dict):
            continue
        descriptor = item.get("MatchedObjectDescriptor", {})
        if not isinstance(descriptor, dict):
            continue
        user_area = descriptor.get("UserArea", {})
        if not isinstance(user_area, dict):
            user_area = {}
        details = user_area.get("Details", {})
        if not isinstance(details, dict):
            details = {}
        title = _text(descriptor.get("PositionTitle"))
        if not title:
            continue
        jobs.append(
            {
                "title": title,
                "organization": _text(descriptor.get("OrganizationName")),
                "location": _text(descriptor.get("PositionLocationDisplay")),
                "description": _job_description(descriptor, details),
                "date_posted": _text(descriptor.get("PublicationStartDate")),
                "source": "USAJOBS",
            }
        )

    if not jobs:
        LOGGER.info("USAJOBS returned no postings; using offline fallback")
        return load_fallback_jobs(job_title)
    return jobs


def scrape_hawaii_jobs(job_title: str) -> list[dict]:
    """Scrape State of Hawaii listings using editable CSS selectors."""
    time.sleep(1)
    try:
        response = requests.get(
            HAWAII_JOBS_URL,
            params={"keywords": job_title},
            headers={
                "User-Agent": os.getenv(
                    "USAJOBS_USER_AGENT", "Job Market Skills Analyzer"
                )
            },
            timeout=15,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as exc:
        LOGGER.warning("State of Hawaii jobs request failed: %s", exc)
        return load_fallback_jobs(job_title)

    soup = BeautifulSoup(response.text, "html.parser")
    jobs = []
    for listing in soup.select(HAWAII_LISTING_SELECTOR):
        title = listing.select_one(HAWAII_TITLE_SELECTOR)
        title_text = title.get_text(" ", strip=True) if title else ""
        if not title_text:
            continue

        organization = listing.select_one(HAWAII_ORGANIZATION_SELECTOR)
        listing_location = listing.select_one(HAWAII_LOCATION_SELECTOR)
        description = listing.select_one(HAWAII_DESCRIPTION_SELECTOR)
        date_posted = listing.select_one(HAWAII_DATE_SELECTOR)
        jobs.append(
            {
                "title": title_text,
                "organization": (
                    organization.get_text(" ", strip=True)
                    if organization
                    else "State of Hawaii"
                ),
                "location": (
                    listing_location.get_text(" ", strip=True)
                    if listing_location
                    else "Hawaii"
                ),
                "description": (
                    description.get_text(" ", strip=True) if description else ""
                ),
                "date_posted": (
                    date_posted.get_text(" ", strip=True) if date_posted else ""
                ),
                "source": "State of Hawaii",
            }
        )

    if not jobs:
        LOGGER.info(
            "State of Hawaii page had no matching listings; using offline fallback"
        )
        return load_fallback_jobs(job_title)
    return jobs
