from __future__ import annotations

import unittest

from app.connectors.courtyard import (
    build_search_queries,
    extract_asset_id,
    parse_marketplace_rows,
)


class CourtyardConnectorTestCase(unittest.TestCase):
    def test_build_search_queries_orders_specific_to_broad(self) -> None:
        queries = build_search_queries(
            card_name="Umbreon Gold Star",
            set_name="POP Series 5",
            card_number="17/17",
            grade=9,
            variant="standard",
        )
        self.assertEqual(
            queries[:4],
            [
                "Umbreon Gold Star POP Series 5 17/17 PSA 9",
                "Umbreon Gold Star 17/17 PSA 9",
                "Umbreon Gold Star POP Series 5 PSA 9",
                "Umbreon Gold Star PSA 9",
            ],
        )

    def test_parse_marketplace_rows_extracts_title_price_and_asset_id(self) -> None:
        rows = parse_marketplace_rows(
            [
                {
                    "href": "https://courtyard.io/asset/6a0a7cbd95ba82a6433ce79eb12f2647e06daf86099ccd0e40eb24a6bf224938",
                    "text": "2021 Pokémon Celebrations #022 Lugia (PSA 9 MINT) $45.00",
                }
            ],
            observed_at="2026-03-23T21:12:22+00:00",
            query="Lugia PSA 9",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            rows[0].external_id,
            "6a0a7cbd95ba82a6433ce79eb12f2647e06daf86099ccd0e40eb24a6bf224938",
        )
        self.assertEqual(rows[0].title, "2021 Pokémon Celebrations #022 Lugia (PSA 9 MINT)")
        self.assertEqual(rows[0].price, 45.0)

    def test_extract_asset_id_returns_none_for_non_asset_urls(self) -> None:
        self.assertIsNone(extract_asset_id("https://courtyard.io/marketplace"))


if __name__ == "__main__":
    unittest.main()
