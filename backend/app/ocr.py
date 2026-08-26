import base64
import json
import os
from io import BytesIO

import httpx
from mistralai.client import Mistral
from mistralai.client.errors.mistralerror import MistralError
from PIL import Image

from . import derive
from .prompts import (
    CLASSIFICATION_PROMPT,
    EXTRACTION_PROMPTS,
    COLUMN_CROP_PREAMBLE,
    PANEL_GAMES,
    STATS_GAMES,
    UNREADABLE_GAMES,
)

CLASSIFICATION_MODEL = "mistral-medium-2508"
EXTRACTION_MODEL = "mistral-medium-2604"

# Screenshots straight from the game run 686-1080px on the short side. Anything much
# smaller has been rescaled or re-compressed somewhere along the way, and the panel's
# thin rules stop resolving: a 1256x515 screenshot-of-the-app read all eight players
# as one team until it was doubled, then split them 4/4 correctly. So small uploads are
# enlarged before they are sent. This prepares the input only — it never touches what
# the model says about it.
MIN_SHORT_SIDE = 600
MAX_UPSCALE = 4


class InvalidImageError(Exception):
    pass


class UnknownGameError(Exception):
    pass


class ExtractionError(Exception):
    pass


class ModelUnavailableError(Exception):
    """The reader was never reached, or answered with a failure of its own."""


# A call can fail in ways that are neither a bad upload nor a bad prompt: the key is
# refused, the rate limit is hit, or the provider is simply unreachable — a Cloudflare
# 522 in front of the API reads exactly like the latter. None of those are this app
# misbehaving, and none of them should reach the page as an unhandled 500 whose body is
# not even JSON.
_UPSTREAM_REASONS = {
    401: "the API key was refused",
    403: "the API key may not use this model",
    404: "the model no longer exists under that name",
    429: "the rate limit was reached",
}


def _complete(client: Mistral, **kwargs):
    """One model call, with the provider's own failures named rather than raised raw.

    Nothing is stored on the way in, so a failure here leaves no half-written record:
    the caller either gets an answer or a ModelUnavailableError.
    """
    try:
        return client.chat.complete(**kwargs)
    except MistralError as exc:
        reason = _UPSTREAM_REASONS.get(
            exc.status_code, "the reading service is unreachable or overloaded"
        )
        raise ModelUnavailableError(
            f"The reading service answered {exc.status_code}: {reason}. "
            "The screenshot was not read, and nothing was stored."
        ) from exc
    except httpx.HTTPError as exc:
        raise ModelUnavailableError(
            f"The reading service could not be reached ({type(exc).__name__}). "
            "The screenshot was not read, and nothing was stored."
        ) from exc


_client: Mistral | None = None


def get_client() -> Mistral:
    """Return the shared Mistral client, building it on first use.

    Raises RuntimeError when MISTRAL_API_KEY is absent, which /analyze turns
    into a 503 — a missing key is a deployment problem, not a bad upload.
    """
    global _client
    if _client is None:
        api_key = os.getenv("MISTRAL_API_KEY")
        if not api_key:
            raise RuntimeError("MISTRAL_API_KEY not found.")
        _client = Mistral(api_key=api_key)
    return _client


def open_upload(data: bytes) -> Image.Image:
    """The uploaded bytes as an image, normalised and validated.

    Going through Pillow normalises whatever the uploader sent (WebP, JPEG, a
    screenshot with an alpha channel) and doubles as validation: anything Pillow
    cannot open raises InvalidImageError.
    """
    try:
        img = Image.open(BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise InvalidImageError(f"Could not read image: {exc}") from exc
    return upscale_small(img)


def as_png_b64(img: Image.Image) -> str:
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def image_to_png_b64(data: bytes) -> str:
    """The whole uploaded screenshot, ready for the vision endpoint."""
    return as_png_b64(open_upload(data))


# How much of the frame's width a side column of unit cards can occupy, and how much
# the crop is then enlarged. Both are deliberately crude: in both games that draw card
# columns the columns sit hard against the outer edges, so a blind fraction reads as
# exactly as a crop placed by hand — measured, not assumed.
#
# COLUMN_SHARE must stay at or below 0.5, or the two crops overlap and a card in the
# middle is read into both columns and counted twice. A test pins this.
COLUMN_SHARE = 0.40
COLUMN_SCALE = 2

# Rome II also draws card columns and benefits from enlarged crops, but its report
# kills come from the centre table. It therefore belongs here, not in
# derive.CARD_KILL_GAMES (whose grids are themselves the score source).
CROPPED_CARD_GAMES = derive.CARD_KILL_GAMES | {"Rome 2 Total War"}


def column_crops(img: Image.Image) -> tuple[str, str]:
    """The left and right edges of the frame, enlarged, as base64 PNGs.

    WHY THIS EXISTS

    A vision model spends a fixed budget of resolution on whatever image it is given,
    so a full screenshot spends most of it on the panel around the cards and leaves
    the kill counts too coarse to read. Attila is the worst case: it packs eight cards
    to a row where Warhammer packs five, so its digits are half the size, and a
    three-digit count occupies about 18 pixels of height in a 1360x765 frame.

    Cropping to a column spends the same budget on the cards alone. ATW_0's left
    column read 2,588 against a true 2,282 from the whole frame — 255 as 555, 271 as
    971 — and reads 0 of 20 wrong from the crop.

    THESE CROPS COST NO EXTRA CALLS

    They travel with the screenshot in the extraction call that was already being
    made, three images in one message, under COLUMN_CROP_PREAMBLE telling the reader
    which image each part of the answer comes from. Splitting them into calls of their
    own would triple the spend for nothing; the API has always taken several images
    per message.

    TWO DEAD ENDS, SO THEY ARE NOT WALKED AGAIN

    Sharpening the PROMPT caps out. Naming the feature that separates each confusable
    digit — a 9 encloses a loop where a 2 encloses nothing, a 5 carries its flat
    stroke on top where a 2 carries it at the bottom — moved ATW_0 from 5 wrong to 4,
    and no further. That guidance is still in the Attila prompt and still earns its
    place; it is simply not the fix.

    Upscaling the WHOLE screenshot makes it worse, which is why MIN_SHORT_SIDE is
    still 600. Probed at 1x/2x/3x: doubling fixed most of ATW_1 but cost ATW_0 a
    dropped card and a hallucinated 3,214 for 255. Enlarging a crop helps because the
    crop is small; enlarging the frame only feeds the model a bigger blur.
    """
    width, height = img.size
    edge = int(width * COLUMN_SHARE)

    def enlarged(box):
        crop = img.crop(box)
        return as_png_b64(
            crop.resize((crop.width * COLUMN_SCALE, crop.height * COLUMN_SCALE),
                        Image.LANCZOS)
        )

    return enlarged((0, 0, edge, height)), enlarged((width - edge, 0, width, height))


def upscale_small(img: Image.Image) -> Image.Image:
    """Enlarge a screenshot whose short side is too small to resolve thin table rules.

    Integer factors only, so pixels stay aligned, and never a reduction: a screenshot
    that arrives at game resolution is returned untouched.
    """
    short_side = min(img.size)
    if short_side >= MIN_SHORT_SIDE:
        return img
    factor = min(-(-MIN_SHORT_SIDE // short_side), MAX_UPSCALE)
    return img.resize((img.width * factor, img.height * factor), Image.LANCZOS)


def classify_game(client: Mistral, image_b64: str) -> str:
    """Identify which game a screenshot comes from.

    The name must be one of the EXTRACTION_PROMPTS keys, since it selects the
    prompt used for the extraction pass; anything else raises UnknownGameError.
    """
    response = _complete(
        client,
        model=CLASSIFICATION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": CLASSIFICATION_PROMPT},
                    {
                        "type": "image_url",
                        "image_url": f"data:image/png;base64,{image_b64}",
                    },
                ],
            }
        ],
        temperature=0,
        random_seed=42,
        max_tokens=32,
    )
    game = response.choices[0].message.content.strip()
    # The prompt offers "Unknown" as an answer, because reading a panel with another
    # game's prompt yields numbers that look right and are not.
    if game == "Unknown":
        raise UnknownGameError(
            "This panel does not match any of the games the reader knows."
        )
    # A game it recognises but cannot read yet. Saying which game it is beats saying
    # nothing, and beats reading it with a neighbouring game's prompt.
    if game in UNREADABLE_GAMES:
        raise UnknownGameError(UNREADABLE_GAMES[game])
    if game not in EXTRACTION_PROMPTS:
        raise UnknownGameError(f"Unrecognized game classification: {game!r}")
    return game


def stats_from_answer(answer: dict) -> dict:
    """Shape one transcribed results table, coercing its cells to int or None.

    Only types are touched. A cell the model could not read stays null instead of
    becoming 0, so an unreadable value keeps looking unread.
    """
    rows = answer.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ExtractionError(f"Model response holds no table rows: {answer}")
    transcribed = []
    for row in rows:
        if not isinstance(row, dict):
            raise ExtractionError(f"Model response holds a malformed row: {row!r}")
        # Seeded so that team and player lead each row, matching the screenshot's
        # own order; the loop below fills the team number in.
        cells = {"team": None, "player": str(row.get("player") or "")}
        for field in derive.INT_FIELDS:
            value = row.get(field)
            cells[field] = None if value is None else int(value)
        transcribed.append(cells)
    outcome = answer.get("outcome")
    duration = answer.get("duration")
    return {
        "outcome": None if outcome is None else str(outcome),
        # Only some panels time the battle; the rest leave this null. Kept as the
        # panel wrote it — a clock reading, not a count of seconds.
        "duration": None if duration is None else str(duration),
        "rows": transcribed,
    }


# Every field name whose value is a count. Everything else a panel holds — column
# labels, group headings, faction and lord names, the verdict, the clock, which side
# a row's cards are on — is text, and text is carried through exactly as the panel
# wrote it.
NUMERIC_FIELDS = frozenset(
    {
        "men_deployed",
        "men_lost",
        "men_remaining",
        "enemies_killed",
        "prisoners",
        "skill_rating",
        "rating_change",
    }
)


def _coerce(value, key=None):
    """Walk one transcribed value, coercing counts and leaving everything else alone.

    The key travels down through lists, so a grid's rows of card kills are coerced by
    the name of the field holding them rather than by their own position.
    """
    if isinstance(value, dict):
        return {name: _coerce(cell, name) for name, cell in value.items()}
    if isinstance(value, list):
        return [_coerce(item, key) for item in value]
    if key in NUMERIC_FIELDS or key == "grid":
        return None if value is None else int(value)
    return value


def coerce_panel(answer: dict) -> dict:
    """Shape one transcribed panel, coercing its counts to int or None.

    Only types are touched, and only for the fields that hold counts. A cell the model
    could not read stays null instead of becoming 0, so an unreadable value keeps
    looking unread.

    Unlike stats_from_answer, this keeps every key the model returned. Clipping the
    answer to a known field list is a quiet decision about what the model is allowed to
    have seen, and a twin cannot be drawn from an answer that has been trimmed.
    """
    if not isinstance(answer, dict):
        raise ExtractionError(f"Model response is not a panel object: {answer!r}")
    return _coerce(answer)


def panel_result(game: str, panel: dict) -> dict:
    """Everything a record needs, from one transcribed panel.

    The panel is kept as it came. stats is projected out of it and the report selected
    out of stats, so the three can never disagree about a number.
    """
    try:
        stats = derive.stats_from_panel(game, panel)
        # Only games whose centre table has no kills derive them from cards. Rome II
        # has side grids too, but its authoritative per-player total is already a
        # centre-table column.
        kill_rows, kill_values = (derive.card_kills_for(panel, 0)
                                  if game in derive.CARD_KILL_GAMES else (None, None))
        report = derive.report_from_stats(
            stats, 0, kill_values=kill_values, kill_rows=kill_rows
        )
    except ValueError as exc:
        # A panel that cannot be projected is an extraction failure, not a server
        # fault: a twin drawn from a misread structure is worse than a refused upload.
        raise ExtractionError(f"Could not read the panel: {exc}") from exc
    return {"panel": panel, "stats": stats, "submitter_index": 0, **report}


def extract_results(
    client: Mistral, image_b64: str, game: str, crops: tuple | None = None
) -> dict:
    """Read one screenshot's numbers off the image.

    A game is read one of two ways. For a game in PANEL_GAMES the prompt returns a
    structure shaped like that game's own screen, and the return value is
    {"panel": ...}: the panel as the model read it, kept whole so the page can draw a
    twin of it. For a game in STATS_GAMES the prompt transcribes a flat results table,
    and the return value is {"stats": ...}, one row per player.

    Either way, everything the report needs is selected out later, in derive.py, and the model's answer is passed through untouched apart from int
    coercion — when the numbers are wrong the fix belongs in prompts.py, so that a
    bad read stays visible instead of being quietly patched up here.

    Raises ExtractionError if the response lacks the fields the prompt asked for.
    """
    # A game that reports kills on unit cards gets its two card columns alongside the
    # whole screen, enlarged, in the same call. One call either way; what changes is
    # how much of the model's resolution lands on the digits.
    prompt = EXTRACTION_PROMPTS[game]
    images = [image_b64]
    if game in CROPPED_CARD_GAMES and crops is not None:
        prompt = COLUMN_CROP_PREAMBLE + prompt
        images = [image_b64, *crops]

    response = _complete(
        client,
        model=EXTRACTION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    *(
                        {"type": "image_url", "image_url": f"data:image/png;base64,{b}"}
                        for b in images
                    ),
                ],
            }
        ],
        response_format={"type": "json_object"},
        temperature=0,
        random_seed=42,
        max_tokens=2048,
    )
    answer = json.loads(response.choices[0].message.content)
    if game in PANEL_GAMES:
        return {"panel": coerce_panel(answer)}
    if game in STATS_GAMES:
        return {"stats": stats_from_answer(answer)}
    raise ExtractionError(
        f"{game} has an extraction prompt but is in neither PANEL_GAMES nor "
        "STATS_GAMES, so there is no way to shape what it returned."
    )


def parse_image(data: bytes) -> dict:
    """Run the full read of one screenshot: classify the game, then extract.

    Two model calls. Returns everything the AnalysisResult columns need: the game, the
    transcription — a panel or a table, depending on how that game is read — the row
    the report was derived from, and the report fields themselves. The submitted player
    defaults to the first transcribed row; the page can change it later without another
    model call.
    """
    client = get_client()
    img = open_upload(data)
    image_b64 = as_png_b64(img)
    game = classify_game(client, image_b64)
    # Cropped only once the game is known, since only two of them read kills off cards.
    crops = column_crops(img) if game in CROPPED_CARD_GAMES else None
    extracted = extract_results(client, image_b64, game, crops)

    panel = extracted.get("panel")
    if panel is not None:
        return {"game": game, **panel_result(game, panel)}

    stats = extracted["stats"]
    submitter_index = 0
    try:
        report = derive.report_from_stats(stats, submitter_index)
    except ValueError as exc:
        # An unusable table is an extraction failure, not a server fault.
        raise ExtractionError(f"Could not derive a report: {exc}") from exc
    return {
        "game": game,
        "panel": None,
        "stats": stats,
        "submitter_index": submitter_index,
        **report,
    }
