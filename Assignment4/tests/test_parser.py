"""Focused tests for job-description skill matching."""

import json
import unittest
from pathlib import Path

from Assignment4.industries import select_skill_library
from Assignment4.parser import extract_general_requirements, normalize_skills


with (Path(__file__).parents[1] / "data" / "synonyms.json").open(
    "r", encoding="utf-8"
) as synonyms_file:
    LIBRARY_DATA = json.load(synonyms_file)

SYNONYM_MAP = select_skill_library("Accountant", LIBRARY_DATA)[1]


class SkillMatchingTests(unittest.TestCase):
    def test_ambiguous_terms_do_not_match_as_standalone_words(self):
        description = (
            "Applicants need access to public records. "
            "Complete section C and submit form R."
        )

        skills = normalize_skills(description, SYNONYM_MAP)

        self.assertNotIn("C", skills)
        self.assertNotIn("R", skills)
        self.assertNotIn("Microsoft Access", skills)

    def test_c_and_r_are_excluded_even_in_programming_context(self):
        description = (
            "Experience with C programming, the R language, and RStudio."
        )

        skills = normalize_skills(description, SYNONYM_MAP)

        self.assertNotIn("C", skills)
        self.assertNotIn("R", skills)

    def test_unambiguous_product_names_still_match(self):
        skills = normalize_skills("Experience with Microsoft Access.", SYNONYM_MAP)

        self.assertEqual(skills, {"Microsoft Access"})

    def test_accounting_description_finds_excel_and_related_skills(self):
        description = (
            "Prepare accounts payable and bank reconciliations using "
            "Microsoft Excel pivot tables, QuickBooks, and GAAP financial reporting."
        )

        skills = normalize_skills(description, SYNONYM_MAP)

        self.assertTrue(
            {
                "Accounts Payable",
                "Excel",
                "Financial Reporting",
                "GAAP",
                "Pivot Tables",
                "QuickBooks",
                "Reconciliation",
            }.issubset(skills)
        )

    def test_extracts_experience_and_certification_requirements(self):
        requirements = extract_general_requirements(
            "At least 3 years of relevant experience required. "
            "Applicants need 5-7 years of experience. "
            "CPA certification preferred; valid license required. "
            "Must communicate clearly with the public."
        )

        self.assertEqual(
            requirements,
            [
                "At least 3 years of relevant experience required",
                "Applicants need 5-7 years of experience",
                "CPA certification preferred",
                "valid license required",
            ],
        )


if __name__ == "__main__":
    unittest.main()
