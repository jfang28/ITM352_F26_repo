"""Tests for readiness scores when market skill data is unavailable."""

import unittest

import pandas as pd
from flask import render_template

from Assignment4 import analyzer
from Assignment4.main import app


class ReadinessDataTests(unittest.TestCase):
    def test_no_recognized_market_skills_returns_no_score(self):
        market_weights = analyzer.compute_market_weights(
            [{"description": "Unrecognized requirements"}], {}
        )

        readiness = analyzer.calculate_readiness(set(), market_weights)

        self.assertIsNone(readiness["readiness_score"])
        self.assertEqual(readiness["total_postings_analyzed"], 1)

    def test_unmatched_resume_with_market_skills_is_a_real_zero(self):
        market_weights = analyzer.compute_market_weights(
            [{"description": "Excel"}], {"Excel": ["excel"]}
        )

        readiness = analyzer.calculate_readiness(set(), market_weights)

        self.assertEqual(readiness["readiness_score"], 0.0)

    def test_readiness_ignores_experience_and_certification_requirements(self):
        postings = [
            {
                "description": (
                    "Python SQL. 3 years of experience required. "
                    "CPA certification preferred."
                )
            }
        ]
        weights = analyzer.compute_market_weights(
            postings, {"Python": ["python"], "SQL": ["sql"]}
        )

        readiness = analyzer.calculate_readiness({"Python"}, weights)

        self.assertEqual(readiness["readiness_score"], 50.0)

    def test_postings_are_ranked_by_skill_coverage_and_keep_requirements_visible(self):
        postings = [
            {
                "title": "Mixed role",
                "description": "Excel and SQL. 2 years of experience required.",
            },
            {"title": "Best role", "description": "Excel"},
            {"title": "No recognized skills", "description": "Team player"},
        ]
        synonym_map = {"Excel": ["excel"], "SQL": ["sql"]}

        ranked = analyzer.rank_postings_by_readiness(
            postings, {"Excel"}, synonym_map
        )

        self.assertEqual([job["title"] for job in ranked], ["Best role", "Mixed role"])
        self.assertEqual(
            [job["readiness_score"] for job in ranked], [100.0, 50.0]
        )
        self.assertEqual(ranked[0]["matched_skills"], ["Excel"])
        self.assertEqual(
            ranked[1]["general_requirements"],
            ["2 years of experience required"],
        )

    def test_template_displays_not_enough_data_instead_of_zero_percent(self):
        with app.test_request_context():
            html = render_template(
                "index.html",
                readiness={
                    "readiness_score": None,
                    "total_postings_analyzed": 1,
                    "missing_skills": [],
                },
                job_title="Accountant",
                industry="Business & Accounting",
                user_skills=[],
                market_rows=[],
                trend_skills=[],
                trend_rows=[],
                job_postings=[],
            )

        self.assertIn("Not enough data to calculate", html)
        self.assertNotIn("0.0%", html)


if __name__ == "__main__":
    unittest.main()
