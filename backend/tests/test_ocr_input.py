import base64
from io import BytesIO

import pytest
from PIL import Image

from app.ocr import InvalidImageError, image_to_png_b64, upscale_small


def png_bytes(width, height):
    buf = BytesIO()
    Image.new("RGB", (width, height), "grey").save(buf, format="PNG")
    return buf.getvalue()


def decoded_size(data):
    return Image.open(BytesIO(base64.b64decode(image_to_png_b64(data)))).size


def test_game_resolution_screenshots_are_sent_untouched():
    # The smallest real asset in the repo is 686px on the short side.
    assert decoded_size(png_bytes(1219, 686)) == (1219, 686)


def test_a_rescaled_screenshot_is_enlarged():
    # The screenshot-of-the-app that merged both team blocks, at 1256x515.
    assert decoded_size(png_bytes(1256, 515)) == (2512, 1030)


@pytest.mark.parametrize(
    "size, expected",
    [
        ((1256, 515), (2512, 1030)),
        ((1200, 599), (2400, 1198)),
        ((1200, 600), (1200, 600)),
        ((1920, 1080), (1920, 1080)),
        ((400, 200), (1200, 600)),
        ((100, 50), (400, 200)),
    ],
)
def test_upscale_factors_are_whole_numbers_and_never_shrink(size, expected):
    assert upscale_small(Image.new("RGB", size)).size == expected


def test_unreadable_upload_is_still_rejected():
    with pytest.raises(InvalidImageError):
        image_to_png_b64(b"this is not an image")


# ── The card columns, cropped out for their own share of the resolution ───────

from app.ocr import COLUMN_SHARE, column_crops  # noqa: E402


def decoded(b64):
    return Image.open(BytesIO(base64.b64decode(b64))).size


def test_each_crop_takes_its_own_edge_of_the_frame():
    left, right = column_crops(Image.new("RGB", (1360, 765)))
    # 40% of the width, doubled, and the full height either side.
    assert decoded(left) == decoded(right) == (int(1360 * COLUMN_SHARE) * 2, 765 * 2)


def test_the_two_crops_are_the_two_ends_and_do_not_overlap():
    """A card counted in both columns would be counted twice."""
    assert COLUMN_SHARE <= 0.5

    frame = Image.new("RGB", (1000, 400), "black")
    # A white block in the leftmost tenth, and nothing else.
    frame.paste(Image.new("RGB", (100, 400), "white"), (0, 0))
    left, right = column_crops(frame)
    assert Image.open(BytesIO(base64.b64decode(left))).getextrema()[0][1] == 255
    assert Image.open(BytesIO(base64.b64decode(right))).getextrema()[0][1] == 0


def test_a_crop_is_enlarged_rather_than_merely_cut():
    """Cutting alone would leave the digits the size they already were."""
    left, _ = column_crops(Image.new("RGB", (1360, 765)))
    assert decoded(left)[1] > 765


# ── One call, three images ────────────────────────────────────────────────────

import json  # noqa: E402

from app import ocr  # noqa: E402


def stub_calls(monkeypatch, game, answer):
    """Run one upload with the model stubbed out, and report what it was asked."""
    calls = []

    def fake_complete(client, **kw):
        content = kw["messages"][0]["content"]
        calls.append(sum(1 for c in content if c["type"] == "image_url"))
        body = game if kw["model"] == ocr.CLASSIFICATION_MODEL else json.dumps(answer)
        return type("R", (), {"choices": [type("C", (), {
            "message": type("M", (), {"content": body})()})()]})()

    monkeypatch.setattr(ocr, "_complete", fake_complete)
    monkeypatch.setattr(ocr, "get_client", lambda: None)
    ocr.parse_image(png_bytes(1360, 765))
    return calls


CARD_ANSWER = {
    "verdict": "Close Victory",
    "left": {"faction": "Himyar", "grid": [[1, 2]]},
    "right": {"faction": "Tanukhids", "grid": [[3, 4]]},
    "columns": [{"label": "General", "field": "player"}],
    "blocks": [
        {"mark": "victor", "rows": [{"player": "a", "cards": "left",
         "men_deployed": 10, "men_lost": 1, "men_remaining": 9}]},
        {"mark": "defeated", "rows": [{"player": "b", "cards": "right",
         "men_deployed": 20, "men_lost": 2, "men_remaining": 18}]},
    ],
}

TABLE_ANSWER = {
    "verdict": "Clear Victory",
    "columns": [{"label": None, "field": "player"}],
    "blocks": [
        {"rows": [{"player": "a", "men_deployed": 10, "men_lost": 1,
                   "men_remaining": 9, "enemies_killed": 5, "prisoners": 1}]},
        {"rows": [{"player": "b", "men_deployed": 20, "men_lost": 2,
                   "men_remaining": 18, "enemies_killed": 6, "prisoners": 2}]},
    ],
}


def test_the_card_columns_ride_along_rather_than_costing_calls_of_their_own(monkeypatch):
    """Three images, one call. Splitting them would triple the spend for nothing."""
    assert stub_calls(monkeypatch, "Attila Total War", CARD_ANSWER) == [1, 3]


def test_a_game_without_card_columns_is_still_read_from_one_image(monkeypatch):
    assert stub_calls(monkeypatch, "Medieval 2 Total War", TABLE_ANSWER) == [1, 1]


def test_a_screenshot_is_never_read_more_than_twice(monkeypatch):
    """Once to name the game, once to read it. Anything more is a regression."""
    assert len(stub_calls(monkeypatch, "Attila Total War", CARD_ANSWER)) == 2
