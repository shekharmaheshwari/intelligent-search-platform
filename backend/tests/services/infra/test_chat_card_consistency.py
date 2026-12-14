# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Product cards shown with a chat answer must be the products the answer names."""
from __future__ import annotations

from isp.services.infra.chat.card_consistency import filter_cards_by_response

CARDS = [
    {"id": "1", "title": "Dolce Shine Eau de"},
    {"id": "2", "title": "Calvin Klein CK One"},
    {"id": "3", "title": "Essence Mascara Lash Princess"},
    {"id": "4", "title": "Olay Ultra Moisture Shea Butter Body Wash"},
    {"id": "5", "title": "Eyeshadow Palette with Mirror"},
]


def ids(cards):
    return [c["id"] for c in cards]


def test_verbatim_titles_are_kept():
    text = "Calvin Klein CK One costs 49.99 and Dolce Shine Eau de costs 69.99."
    assert ids(filter_cards_by_response(CARDS, text)) == ["1", "2"]


def test_reordered_names_do_not_fall_back_to_every_card():
    # Seen live: the model renamed both perfumes, nothing matched verbatim,
    # and the answer showed mascara, body wash and eyeshadow cards as well.
    text = ("The following perfumes are under 75 dollars:\n"
            "1. **CK One by Calvin Klein** - Price: 49.99\n"
            "2. **Dolce Shine by Dolce & Gabbana** - Price: 69.99")
    assert ids(filter_cards_by_response(CARDS, text)) == ["1", "2"]


def test_no_mention_at_all_still_shows_every_card():
    text = "Here are some options you might like."
    assert ids(filter_cards_by_response(CARDS, text)) == ids(CARDS)


def test_loose_pass_does_not_match_a_longer_model_name():
    cards = [{"id": "a", "title": "Pixel 9"}, {"id": "b", "title": "Pixel 9a"}]
    # Verbatim pass handles this; the loose pass must not add "Pixel 9" for "Pixel 9a".
    assert ids(filter_cards_by_response(cards, "Try the Pixel 9a.")) == ["b"]


def test_single_word_titles_need_a_verbatim_mention():
    cards = [{"id": "a", "title": "Apple"}, {"id": "b", "title": "Kiwi Fruit"}]
    # "apple" appears only inside another word; one common word is too weak to count loosely.
    assert ids(filter_cards_by_response(cards, "Pineapples are in season.")) == ["a", "b"]
