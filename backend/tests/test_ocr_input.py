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
