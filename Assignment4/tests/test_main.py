"""Tests for the primary app's live-only job search form."""

import io
import unittest
from unittest.mock import patch

from Assignment4 import main


class MainAppJobSourceTests(unittest.TestCase):
    def setUp(self):
        self.client = main.app.test_client()

    def test_form_no_longer_offers_offline_sample_postings(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"Use offline sample postings", response.data)

    def test_stale_offline_form_value_does_not_bypass_live_search(self):
        postings = [
            {
                "title": "Data Analyst",
                "description": (
                    "Python SQL. 2 years of experience required. "
                    "CPA certification preferred."
                ),
                "source": "USAJOBS",
            }
        ]
        with patch.object(
            main.parser, "extract_resume_text", return_value="Python"
        ):
            with patch.object(
                main.scraper, "fetch_usajobs", return_value=postings
            ) as fetch_usajobs:
                with patch.object(
                    main.scraper, "scrape_hawaii_jobs", return_value=[]
                ) as scrape_hawaii:
                    with patch.object(
                        main.scraper, "load_fallback_jobs"
                    ) as load_fallback:
                        with patch.object(main.storage, "save_snapshot"):
                            with patch.object(
                                main.storage,
                                "get_historical_trends",
                                return_value={"dates": [], "series": {}},
                            ):
                                response = self.client.post(
                                    "/",
                                    data={
                                        "job_title": "Data Analyst",
                                        "location": "Honolulu, HI",
                                        "offline": "on",
                                        "resume": (
                                            io.BytesIO(b"resume"),
                                            "resume.txt",
                                        ),
                                    },
                                    content_type="multipart/form-data",
                                )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'role="progressbar"', response.data)
        self.assertIn(b'aria-valuenow="50.0"', response.data)
        self.assertIn(b"Top 5 Matching Job Postings", response.data)
        self.assertIn(b"50.0%", response.data)
        self.assertIn(b"2 years of experience required", response.data)
        self.assertIn(b"CPA certification preferred", response.data)
        self.assertNotIn(b"<th>General requirements</th>", response.data)
        fetch_usajobs.assert_called_once_with(
            "Data Analyst", location="Honolulu, HI"
        )
        scrape_hawaii.assert_called_once_with("Data Analyst")
        load_fallback.assert_not_called()


if __name__ == "__main__":
    unittest.main()
