from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CardSeed:
    slug: str
    name: str
    set_name: str
    card_number: str
    variant: str = "standard"


TRACKED_CARDS: list[CardSeed] = [
    CardSeed("charizard-base-set-4-102", "Charizard", "Base Set", "4/102"),
    CardSeed("blastoise-base-set-2-102", "Blastoise", "Base Set", "2/102"),
    CardSeed("venusaur-base-set-15-102", "Venusaur", "Base Set", "15/102"),
    CardSeed("shadowless-charizard-base-set-4-102", "Charizard", "Base Set", "4/102", "shadowless"),
    CardSeed("pikachu-illustrator-promo", "Pikachu Illustrator", "Promo", "Illus."),
    CardSeed("lugia-neo-genesis-9-111", "Lugia", "Neo Genesis", "9/111"),
    CardSeed("shining-charizard-neo-destiny-107-105", "Shining Charizard", "Neo Destiny", "107/105"),
    CardSeed("shining-mewtwo-neo-destiny-109-105", "Shining Mewtwo", "Neo Destiny", "109/105"),
    CardSeed("umbreon-gold-star-pop-series-5-17", "Umbreon Gold Star", "POP Series 5", "17/17"),
    CardSeed("espeon-gold-star-pop-series-5-16", "Espeon Gold Star", "POP Series 5", "16/17"),
    CardSeed("rayquaza-gold-star-ex-deoxys-107-107", "Rayquaza Gold Star", "EX Deoxys", "107/107"),
    CardSeed("charizard-gold-star-dragon-frontiers-100-101", "Charizard Gold Star", "Dragon Frontiers", "100/101"),
    CardSeed("mew-gold-star-dragon-frontiers-101-101", "Mew Gold Star", "Dragon Frontiers", "101/101"),
    CardSeed("pikachu-gold-star-holon-phantoms-104-110", "Pikachu Gold Star", "Holon Phantoms", "104/110"),
    CardSeed("gyarados-gold-star-holon-phantoms-102-110", "Gyarados Gold Star", "Holon Phantoms", "102/110"),
    CardSeed("latias-gold-star-dragon-frontiers-105-101", "Latias Gold Star", "Dragon Frontiers", "105/101"),
    CardSeed("latios-gold-star-dragon-frontiers-106-101", "Latios Gold Star", "Dragon Frontiers", "106/101"),
    CardSeed("groudon-gold-star-team-magma-vs-aqua-102-95", "Groudon Gold Star", "Team Magma vs Team Aqua", "102/95"),
    CardSeed("treecko-gold-star-team-rocket-returns-109-109", "Treecko Gold Star", "Team Rocket Returns", "109/109"),
    CardSeed("torchic-gold-star-team-rocket-returns-108-109", "Torchic Gold Star", "Team Rocket Returns", "108/109"),
    CardSeed("mudkip-gold-star-team-rocket-returns-107-109", "Mudkip Gold Star", "Team Rocket Returns", "107/109"),
    CardSeed("crystal-charizard-skyridge-146-144", "Crystal Charizard", "Skyridge", "146/144"),
    CardSeed("crystal-lugia-aquapolis-149-147", "Crystal Lugia", "Aquapolis", "149/147"),
    CardSeed("crystal-ho-oh-skyridge-149-144", "Crystal Ho-Oh", "Skyridge", "149/144"),
    CardSeed("tyranitar-expedition-66-165-holo", "Tyranitar", "Expedition", "66/165", "holo"),
]


OBSERVED_INSTRUMENTS = [
    {
        "card_slug": "charizard-base-set-4-102",
        "grade": 10,
        "base_price": 275000.0,
        "sources": ["ebay", "collector-crypt"],
    },
    {
        "card_slug": "shadowless-charizard-base-set-4-102",
        "grade": 10,
        "base_price": 345000.0,
        "sources": ["ebay"],
    },
    {
        "card_slug": "blastoise-base-set-2-102",
        "grade": 10,
        "base_price": 58000.0,
        "sources": ["ebay", "walmart"],
    },
    {
        "card_slug": "lugia-neo-genesis-9-111",
        "grade": 10,
        "base_price": 188000.0,
        "sources": ["ebay", "courtyard"],
    },
    {
        "card_slug": "shining-charizard-neo-destiny-107-105",
        "grade": 10,
        "base_price": 115000.0,
        "sources": ["ebay"],
    },
    {
        "card_slug": "umbreon-gold-star-pop-series-5-17",
        "grade": 9,
        "base_price": 41000.0,
        "sources": ["ebay", "collector-crypt"],
    },
    {
        "card_slug": "rayquaza-gold-star-ex-deoxys-107-107",
        "grade": 10,
        "base_price": 210000.0,
        "sources": ["ebay", "courtyard"],
    },
    {
        "card_slug": "pikachu-illustrator-promo",
        "grade": 9,
        "base_price": 4600000.0,
        "sources": ["ebay"],
    },
    {
        "card_slug": "crystal-charizard-skyridge-146-144",
        "grade": 10,
        "base_price": 152000.0,
        "sources": ["ebay", "walmart"],
    },
    {
        "card_slug": "charizard-gold-star-dragon-frontiers-100-101",
        "grade": 10,
        "base_price": 145000.0,
        "sources": ["ebay"],
    },
]
