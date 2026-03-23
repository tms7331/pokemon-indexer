from __future__ import annotations

import unittest

from app.normalization import extract_psa_grade, validate_title_for_card


class NormalizationTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.target_card = {
            "id": 1,
            "slug": "charizard-base-set-4-102",
            "name": "Charizard",
            "set_name": "Base Set",
            "card_number": "4/102",
            "variant": "standard",
        }
        self.related_cards = [
            self.target_card,
            {
                "id": 2,
                "slug": "shadowless-charizard-base-set-4-102",
                "name": "Charizard",
                "set_name": "Base Set",
                "card_number": "4/102",
                "variant": "shadowless",
            },
        ]

    def test_extract_psa_grade(self) -> None:
        self.assertEqual(extract_psa_grade("Pokemon Charizard PSA 10 Holo"), 10)
        self.assertIsNone(extract_psa_grade("Pokemon Charizard raw card"))

    def test_validate_standard_match(self) -> None:
        result = validate_title_for_card(
            title="Pokemon Charizard Base Set 4/102 PSA 10 holo",
            expected_grade=10,
            target_card=self.target_card,
            related_cards=self.related_cards,
        )
        self.assertTrue(result.matched)
        self.assertFalse(result.ambiguous)

    def test_validate_variant_conflict_goes_ambiguous(self) -> None:
        result = validate_title_for_card(
            title="Pokemon Charizard Shadowless Base Set 4/102 PSA 10 holo",
            expected_grade=10,
            target_card=self.target_card,
            related_cards=self.related_cards,
        )
        self.assertFalse(result.matched)
        self.assertTrue(result.ambiguous)
        self.assertIn(2, result.candidate_card_ids)

    def test_missing_set_and_number_goes_ambiguous(self) -> None:
        result = validate_title_for_card(
            title="Pokemon Charizard PSA 10 holo",
            expected_grade=10,
            target_card=self.target_card,
            related_cards=self.related_cards,
        )
        self.assertFalse(result.matched)
        self.assertTrue(result.ambiguous)


if __name__ == "__main__":
    unittest.main()
