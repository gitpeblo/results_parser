"""The three pages, and the images they lean on.

Every page is one file over the same stylesheet, so a texture renamed in the CSS, or a
script dropped from a page, breaks the skin with no error anywhere. These read the
files rather than the running server: no database, no model call.
"""

import re
from pathlib import Path

import pytest

from app.main import PAGES, STATIC_DIR
from app.prompts import EXTRACTION_PROMPTS, UNREADABLE_GAMES

# Every url("/static/...") and src="/static/..." in a stylesheet or page.
ASSET_REFERENCE = re.compile(r'["\'(](/static/[^"\')]+)["\')]')


def referenced(text: str) -> set[str]:
    return set(ASSET_REFERENCE.findall(text))


def as_path(reference: str) -> Path:
    return STATIC_DIR / reference[len("/static/"):]


@pytest.mark.parametrize("route,filename", sorted(PAGES.items()))
def test_every_route_has_its_own_page(route, filename):
    assert (STATIC_DIR / filename).is_file()


def test_the_three_pages_are_three_files():
    assert len(set(PAGES.values())) == 3


@pytest.mark.parametrize("filename", sorted(PAGES.values()))
def test_every_page_wears_the_skin(filename):
    page = (STATIC_DIR / filename).read_text()
    assert "/static/styles.css" in page
    assert "Barlow+Condensed" in page and "JetBrains+Mono" in page
    # The parchment-and-brass pass used these two; the skin uses neither.
    assert "Cinzel" not in page and "Alegreya" not in page


@pytest.mark.parametrize("filename", sorted(PAGES.values()))
def test_every_page_loads_the_shared_reckoning_first(filename):
    page = (STATIC_DIR / filename).read_text()
    # A page script calls into common.js the moment it runs, so common.js goes first.
    assert page.index("/static/common.js") < page.index("</body>")
    # The upload page also loads the twin renderer; the other two draw no panel.
    assert page.count("<script src=") == (3 if filename == "index.html" else 2)


@pytest.mark.parametrize("filename", sorted(PAGES.values()) + ["styles.css"])
def test_every_asset_a_file_names_is_on_disk(filename):
    missing = sorted(
        reference for reference in referenced((STATIC_DIR / filename).read_text())
        if not as_path(reference).exists()
    )
    assert missing == []


def test_the_upload_page_offers_every_game_that_can_be_read():
    """The chips are a promise: each names a game a prompt can actually transcribe.

    A game the classifier merely recognises — Rome 2, until a screenshot exists to
    write its prompt against — is deliberately not among them.
    """
    page = (STATIC_DIR / "index.html").read_text()
    offered = set(re.findall(r'data-game="([^"]+)"', page))
    assert offered == set(EXTRACTION_PROMPTS)
    assert offered.isdisjoint(UNREADABLE_GAMES)


# ── The prompts that return a panel ───────────────────────────────────────────

from app.prompts import PANEL_GAMES, PROMPT_ATTILA, PROMPT_WARHAMMER3  # noqa: E402

# Keyed by game so a failure names the game rather than printing the whole prompt.
# Games join as their panel prompt is written.
PANEL_PROMPTS = {
    "Warhammer 3 Total War": PROMPT_WARHAMMER3,
    "Attila Total War": PROMPT_ATTILA,
}

# Each key here is one the projection in derive.py or the renderer in twin.js goes
# looking for, so a prompt that stops asking for one breaks a twin with no error
# anywhere.
PANEL_KEYS = ('"left"', '"right"', '"columns"', '"blocks"', '"cards"', '"mark"')


@pytest.mark.parametrize("game", sorted(PANEL_PROMPTS))
@pytest.mark.parametrize("key", PANEL_KEYS)
def test_a_panel_prompt_asks_for_every_key_its_twin_reads(game, key):
    assert key in PANEL_PROMPTS[game]


@pytest.mark.parametrize("game", sorted(PANEL_PROMPTS))
def test_a_panel_prompt_no_longer_returns_the_flat_table(game):
    prompt = PANEL_PROMPTS[game]
    assert "left_rows" not in prompt and "right_rows" not in prompt


@pytest.mark.parametrize("game", sorted(PANEL_GAMES))
def test_every_game_read_as_a_panel_has_a_layout_to_draw_it(game):
    """A prompt that returns a panel with no descriptor renders nothing, silently."""
    assert f"'{game}'" in (STATIC_DIR / "twin.js").read_text()


def test_the_upload_page_loads_the_twin_renderer():
    page = (STATIC_DIR / "index.html").read_text()
    assert "/static/twin.js" in page
    # twin.js calls el() and fmtInt() the moment it runs, so common.js goes first.
    assert page.index("/static/common.js") < page.index("/static/twin.js")


def test_the_record_and_the_scores_are_both_shown_without_a_click():
    """The twin says what the panel said and the scoreboard what it was worth, both
    on the page. The only thing behind a click is the screenshot at size."""
    page = (STATIC_DIR / "index.html").read_text()
    assert '<div id="twin"' in page
    assert '<div id="score-rows">' in page
    assert '<div class="modal-inspect"' in page


def test_nothing_is_left_of_the_pane_the_scoreboard_replaced():
    """Its tiles and its picker are both on the page now, so a button opening a
    second copy of them would be two answers to the same question."""
    page = (STATIC_DIR / "index.html").read_text()
    for gone in ('id="modal-score"', 'id="stat-score"', 'id="picker-rows"',
                 'id="change-submitter"', 'id="inspect"'):
        assert gone not in page, gone


# ── The twin reads English whatever the panel's language ──────────────────────

TWIN_JS = (STATIC_DIR / "twin.js").read_text()

# Every field a panel row can carry a value under, and the English word the twin puts
# at the head of its column. A field with no word here would fall back to the panel's
# own — German on a German screenshot — which is the thing this is here to prevent.
TRANSLATED_FIELDS = (
    "player", "men_deployed", "men_lost", "men_remaining",
    "enemies_killed", "prisoners", "skill_rating", "rating_change", "achievements",
)


@pytest.mark.parametrize("field", TRANSLATED_FIELDS)
def test_every_column_a_panel_can_show_has_an_english_heading(field):
    labels = TWIN_JS[TWIN_JS.index("const FIELD_LABELS"):TWIN_JS.index("};", TWIN_JS.index("const FIELD_LABELS"))]
    assert f"{field}:" in labels


@pytest.mark.parametrize("role", ["own", "allied", "enemy"])
def test_every_role_rome_can_name_has_an_english_heading(role):
    headings = TWIN_JS[TWIN_JS.index("const ROLE_HEADINGS"):TWIN_JS.index("};", TWIN_JS.index("const ROLE_HEADINGS"))]
    assert f"{role}:" in headings


def test_the_panels_own_wording_is_kept_rather_than_discarded():
    """English replaces the panel's word on screen; it must not lose it."""
    assert "keepOriginal" in TWIN_JS
    assert "On the panel:" in TWIN_JS


def test_rome2_prompt_requests_english_faction_names():
    from app.prompts import PROMPT_ROME2

    assert '"faction_en"' in PROMPT_ROME2
    assert '"Pontus"' in PROMPT_ROME2 and '"Rome"' in PROMPT_ROME2


def test_rome2_prompt_links_each_card_grid_to_its_selected_player():
    from app.prompts import PROMPT_ROME2

    assert '"cards": "left"' in PROMPT_ROME2
    assert '"cards": "right"' in PROMPT_ROME2
    assert "visible selection/highlight" in PROMPT_ROME2


def test_warhammer_twin_uses_framed_three_panel_layout():
    assert "'Warhammer 3 Total War'" in TWIN_JS
    assert "framedBlocks: true" in TWIN_JS
    assert "twin-warhammer" in TWIN_JS


def test_attila_twin_uses_its_continuous_three_panel_layout():
    assert "'Attila Total War'" in TWIN_JS
    assert "className: 'twin-attila'" in TWIN_JS


def test_medieval_twin_uses_an_unlabelled_name_column():
    assert "'Medieval 2 Total War'" in TWIN_JS
    assert "className: 'twin-medieval'" in TWIN_JS
    assert "blankNameHeader: true" in TWIN_JS


def test_napoleon_twin_places_the_verdict_above_its_tabs():
    assert "'Napoleon Total War'" in TWIN_JS
    assert "verdictFirst: true" in TWIN_JS
    assert "className: 'twin-napoleon'" in TWIN_JS


def test_shogun_twin_uses_a_shared_header_and_result_gutters():
    assert "'Shogun 2 Total War'" in TWIN_JS
    assert "className: 'twin-shogun'" in TWIN_JS


def test_a_field_the_twin_has_no_word_for_keeps_the_panels_own():
    """The fallback is what stops an unlisted column rendering as a blank heading."""
    assert "english || own" in TWIN_JS


def test_the_scoreboard_reckons_where_every_page_reckons():
    """One definition of a score, in common.js, so the scoreboard cannot disagree
    with the stored record or with the stats and players pages."""
    common = (STATIC_DIR / "common.js").read_text()
    assert "function playerScores(" in common
    assert "function playerScores(" not in (STATIC_DIR / "app.js").read_text()
