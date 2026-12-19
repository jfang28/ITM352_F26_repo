"""Route tests for the Phase 3 dashboard."""

import csv
import io
import unittest
from unittest.mock import patch

from Assignment4 import app as dashboard


class DashboardRouteTests(unittest.TestCase):
    def setUp(self):
        dashboard.app.config.update(TESTING=True)
        self.client = dashboard.app.test_client()

    def test_get_renders_the_dashboard_and_demo_action(self):
        response = self.client.get("/")
        stylesheet = self.client.get("/static/style.css")
        stylesheet.close()

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Load Demo Snapshot", response.data)
        self.assertIn(b"Analyze Market Readiness", response.data)
        self.assertEqual(stylesheet.status_code, 200)

    def test_empty_live_results_load_cached_postings_and_flash_notice(self):
        cached_postings = [
            {
                "title": "Data Analyst",
                "description": "Python SQL",
                "source": dashboard.scraper.FALLBACK_SOURCE,
            }
        ]
        with patch.object(
            dashboard.scraper, "fetch_usajobs", return_value=cached_postings
        ):
            with patch.object(
                dashboard.scraper, "scrape_hawaii_jobs", return_value=cached_postings
            ):
                with patch.object(
                    dashboard.scraper,
                    "load_fallback_jobs",
                    return_value=cached_postings,
                ) as load_fallback:
                    with patch.object(
                        dashboard.parser,
                        "extract_resume_text",
                        return_value="Python",
                    ):
                        with patch.object(dashboard.storage, "save_snapshot"):
                            with patch.object(
                                dashboard.storage,
                                "get_historical_trends",
                                return_value={"dates": [], "series": {}},
                            ):
                                response = self.client.post(
                                    "/",
                                    data={
                                        "job_title": "Data Analyst",
                                        "resume": (
                                            io.BytesIO(b"resume"),
                                            "resume.txt",
                                        ),
                                    },
                                    content_type="multipart/form-data",
                                )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"cached fallback data is being used", response.data)
        load_fallback.assert_called_once()

    def test_no_recognized_posting_skills_shows_unavailable_readiness(self):
        postings = [
            {
                "title": "Data Analyst",
                "description": "Unlisted specialized requirements",
                "source": "USAJOBS",
            }
        ]
        with patch.object(
            dashboard.scraper, "fetch_usajobs", return_value=postings
        ):
            with patch.object(dashboard.scraper, "scrape_hawaii_jobs", return_value=[]):
                with patch.object(
                    dashboard.parser, "extract_resume_text", return_value=""
                ):
                    with patch.object(
                        dashboard.storage, "save_snapshot"
                    ) as save_snapshot:
                        with patch.object(
                            dashboard.storage,
                            "get_historical_trends",
                            return_value={"dates": [], "series": {}},
                        ):
                            response = self.client.post(
                                "/",
                                data={
                                    "job_title": "Data Analyst",
                                    "resume": (
                                        io.BytesIO(b"resume"),
                                        "resume.txt",
                                    ),
                                },
                                content_type="multipart/form-data",
                            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Not enough data to calculate", response.data)
        self.assertNotIn(b"0.0%", response.data)
        save_snapshot.assert_not_called()

    def test_analysis_uses_entered_title_and_exports_sorted_gap_rows(self):
        postings = [
            {
                "title": "Data Analyst",
                "description": (
                    "Python SQL Excel. 2 years of experience required. "
                    "CPA certification preferred."
                ),
                "source": "USAJOBS",
            }
        ]
        history = {"dates": ["2026-12-18"], "series": {"Python": [100.0]}}
        with patch.object(
            dashboard.scraper, "fetch_usajobs", return_value=postings
        ) as fetch_usajobs:
            with patch.object(
                dashboard.scraper, "scrape_hawaii_jobs", return_value=[]
            ) as scrape_hawaii:
                with patch.object(
                    dashboard.parser,
                    "extract_resume_text",
                    return_value="Python",
                ):
                    with patch.object(dashboard.storage, "save_snapshot"):
                        with patch.object(
                            dashboard.storage,
                            "get_historical_trends",
                            return_value=history,
                        ):
                            response = self.client.post(
                                "/",
                                data={
                                    "job_title": "Data Analyst",
                                    "location": "Honolulu, HI",
                                    "resume": (io.BytesIO(b"resume"), "resume.txt"),
                                },
                                content_type="multipart/form-data",
                            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Technology &amp; IT", response.data)
        self.assertIn(b'role="progressbar"', response.data)
        self.assertIn(b'aria-valuenow="33.3"', response.data)
        self.assertIn(b"Top 5 Matching Job Postings", response.data)
        self.assertIn(b"Data Analyst", response.data)
        self.assertIn(b"2 years of experience required", response.data)
        self.assertIn(b"CPA certification preferred", response.data)
        fetch_usajobs.assert_called_once_with(
            "Data Analyst", location="Honolulu, HI"
        )
        scrape_hawaii.assert_called_once_with("Data Analyst")

        run_id = next(reversed(dashboard.EXPORT_REPORTS))
        export_response = self.client.get(f"/export/{run_id}")
        rows = list(csv.DictReader(io.StringIO(export_response.get_data(as_text=True))))
        self.assertEqual(export_response.status_code, 200)
        self.assertEqual(
            [row["skill"] for row in rows],
            sorted(
                [row["skill"] for row in rows],
                key=lambda skill: skill.casefold(),
            ),
        )
        self.assertEqual(
            [row["status"] for row in rows],
            ["Missing", "Matched", "Missing"],
        )

    def test_demo_uses_cached_data_without_calling_live_sources(self):
        postings = [
            {
                "title": "Data Analyst",
                "description": "Python pandas SQL Excel Tableau",
                "source": dashboard.scraper.FALLBACK_SOURCE,
            }
        ]
        history = {
            "dates": ["2026-12-17", "2026-12-18"],
            "series": {"Python": [70.0, 80.0]},
        }
        with patch.object(
            dashboard.scraper, "load_fallback_jobs", return_value=postings
        ) as load_fallback:
            with patch.object(dashboard.scraper, "fetch_usajobs") as fetch_usajobs:
                with patch.object(
                    dashboard.scraper, "scrape_hawaii_jobs"
                ) as scrape_hawaii:
                    with patch.object(
                        dashboard.storage,
                        "get_historical_trends",
                        return_value=history,
                    ):
                        response = self.client.post(
                            "/", data={"action": "demo"}
                        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Offline demo snapshot loaded", response.data)
        self.assertIn(b"Historical Demand", response.data)
        load_fallback.assert_called_once_with(
            "Data Analyst", fallback_path=str(dashboard.FALLBACK_PATH)
        )
        fetch_usajobs.assert_not_called()
        scrape_hawaii.assert_not_called()

    def test_missing_export_run_returns_404(self):
        response = self.client.get("/export/expired-run-id")

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
