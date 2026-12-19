"""Tests for automatic industry selection and skill-library isolation."""

import json
import unittest
from pathlib import Path

from Assignment4.industries import select_skill_library


with (Path(__file__).parents[1] / "data" / "synonyms.json").open(
    "r", encoding="utf-8"
) as synonyms_file:
    LIBRARY_DATA = json.load(synonyms_file)


class IndustryLibraryTests(unittest.TestCase):
    def test_job_titles_select_the_expected_industry(self):
        expected_industries = {
            "Accountant": "Business & Accounting",
            "Registered Nurse": "Healthcare",
            "Software Developer": "Technology & IT",
            "Elementary School Teacher": "Education",
            "Civil Engineer": "Engineering",
            "Program Specialist": "General / Cross-industry",
        }

        for job_title, expected in expected_industries.items():
            with self.subTest(job_title=job_title):
                industry, _ = select_skill_library(job_title, LIBRARY_DATA)
                self.assertEqual(industry, expected)

    def test_common_and_industry_skills_are_combined_without_leakage(self):
        _, business_skills = select_skill_library("Accountant", LIBRARY_DATA)
        _, healthcare_skills = select_skill_library(
            "Registered Nurse", LIBRARY_DATA
        )

        self.assertIn("Excel", business_skills)
        self.assertIn("Accounts Payable", business_skills)
        self.assertNotIn("HIPAA", business_skills)
        self.assertIn("Excel", healthcare_skills)
        self.assertIn("HIPAA", healthcare_skills)
        self.assertNotIn("Accounts Payable", healthcare_skills)


if __name__ == "__main__":
    unittest.main()
