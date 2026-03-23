from __future__ import annotations

import unittest

from app.connectors.reddit import build_search_queries


class RedditConnectorTestCase(unittest.TestCase):
    def test_build_search_queries_dedupes_and_includes_set(self) -> None:
        queries = build_search_queries(
            {
                "name": "Umbreon Gold Star",
                "set_name": "POP Series 5",
                "variant": "standard",
            }
        )
        self.assertEqual(
            queries,
            [
                '"Umbreon Gold Star" pokemon',
                '"Umbreon Gold Star" "POP Series 5" pokemon',
            ],
        )

    def test_build_search_queries_includes_variant_when_nonstandard(self) -> None:
        queries = build_search_queries(
            {
                "name": "Charizard",
                "set_name": "Base Set",
                "variant": "shadowless",
            }
        )
        self.assertIn('"Charizard" "shadowless" pokemon', queries)


if __name__ == "__main__":
    unittest.main()
