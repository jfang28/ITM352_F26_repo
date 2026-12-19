"""Focused tests for extracting job-description content from USAJOBS."""

import os
import unittest
from unittest.mock import patch

from Assignment4 import scraper


class USAJobsDescriptionTests(unittest.TestCase):
    def test_description_includes_formatted_text_and_qualification_summary(self):
        payload = {
            "SearchResult": {
                "SearchResultItems": [
                    {
                        "MatchedObjectDescriptor": {
                            "PositionTitle": "Data Analyst",
                            "QualificationSummary": "Experience with SQL.",
                            "PositionFormattedDescription": [
                                {
                                    "Label": "Duties",
                                    "LabelDescription": (
                                        "<p>Use <strong>Microsoft</strong> Excel, "
                                        "Python and Tableau.</p><ul>"
                                        "<li>2 years of experience required</li>"
                                        "<li>CPA certification preferred</li></ul>"
                                    ),
                                }
                            ],
                            "UserArea": {
                                "Details": {"JobSummary": "Analyze public data."}
                            },
                        }
                    }
                ]
            }
        }

        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return payload

        with patch.dict(
            os.environ,
            {
                "USAJOBS_API_KEY": "test-key",
                "USAJOBS_USER_AGENT": "test-agent",
            },
        ):
            with patch.object(scraper.requests, "get", return_value=Response()):
                postings = scraper.fetch_usajobs("Data Analyst")

        description = postings[0]["description"]
        self.assertIn("Experience with SQL.", description)
        self.assertIn("Python and Tableau.", description)
        self.assertIn("Microsoft Excel", description)
        self.assertIn("2 years of experience required", description)
        self.assertIn("CPA certification preferred", description)
        self.assertIn("Analyze public data.", description)


if __name__ == "__main__":
    unittest.main()
