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


def image_to_png_b64(data: bytes) -> str:
    """Re-encode uploaded image bytes as base64 PNG for the vision endpoint.

    Going through Pillow normalises whatever the uploader sent (WebP, JPEG,
    a screenshot with an alpha channel) and doubles as validation: anything
    Pillow cannot open raises InvalidImageError.
    """
    try:
        img = Image.open(BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise InvalidImageError(f"Could not read image: {exc}") from exc
    img = upscale_small(img)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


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


def extract_results(client: Mistral, image_b64: str, game: str) -> dict:
    """Read one screenshot's numbers off the image.

    For a game in STATS_GAMES the prompt transcribes the whole results table, and
    the return value is {"stats": ...}: the table as the model read it, one row per
    player. Everything the report needs is selected out of it later, in derive.py.

    For the other games the return value is the report numbers themselves —
    "kill_values" and "enemy_deployed_values" as flat int lists, plus "kill_rows":
    the model's card grid exactly as it came back, empty slots included, so the page
    can lay the kills out in the screenshot's own rows. It is None for games that
    report kills as a flat list.

    Either way the model's answer is passed through untouched apart from int
    coercion — when the numbers are wrong the fix belongs in prompts.py, so that a
    bad read stays visible instead of being quietly patched up here.

    Raises ExtractionError if the response lacks the fields the prompt asked for.
    """
    response = _complete(
        client,
        model=EXTRACTION_MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPTS[game]},
                    {
                        "type": "image_url",
                        "image_url": f"data:image/png;base64,{image_b64}",
                    },
                ],
            }
        ],
        response_format={"type": "json_object"},
        temperature=0,
        random_seed=42,
        max_tokens=2048,
    )
    answer = json.loads(response.choices[0].message.content)
    if game in STATS_GAMES:
        extracted = {"stats": stats_from_answer(answer)}
        # Warhammer transcribes a table AND both card grids, because its kills are on
        # the cards rather than in the table.
        rows = answer.get("left_rows")
        if isinstance(rows, list):
            extracted["kill_rows"] = rows
            extracted["kill_values"] = [
                int(v) for row in rows for v in row if v is not None
            ]
        return extracted
    kill_values = answer.get("kill_values")
    # Passed straight through to the page, which lays the kills back out in the
    # screenshot's own rows. None for games that report kills as a flat list.
    kill_rows = None
    if kill_values is None:
        # Warhammer 3 reports both armies' cards as a grid, so that neither panel
        # bleeds into the other. Empty card slots come back as null.
        rows = answer.get("left_rows")
        if not isinstance(rows, list):
            raise ExtractionError(f"Model response missing expected fields: {answer}")
        kill_rows = rows
        kill_values = [v for row in rows for v in row if v is not None]
    enemy_deployed_values = answer.get("enemy_deployed_values")
    if not isinstance(kill_values, list) or not isinstance(enemy_deployed_values, list):
        raise ExtractionError(f"Model response missing expected fields: {answer}")
    # Only the card-grid games report a name here; it is the submitter's, since those
    # panels always put the submitting player's army on the same side.
    player = answer.get("player")
    return {
        "player": "" if player is None else str(player),
        "kill_values": [int(v) for v in kill_values],
        "kill_rows": kill_rows,
        "enemy_deployed_values": [int(v) for v in enemy_deployed_values],
    }


def parse_image(data: bytes) -> dict:
    """Run the full read of one screenshot: classify the game, then extract.

    Two model calls. Returns everything the AnalysisResult columns need: the game,
    the report fields, and — for the games whose prompt transcribes the whole table
    — that transcription plus the row the report was derived from. The submitted
    player defaults to the first transcribed row; the page can change it later
    without another model call.
    """
    client = get_client()
    image_b64 = image_to_png_b64(data)
    game = classify_game(client, image_b64)
    extracted = extract_results(client, image_b64, game)

    stats = extracted.get("stats")
    if stats is not None:
        submitter_index = 0
        try:
            report = derive.report_from_stats(
                stats,
                submitter_index,
                kill_values=extracted.get("kill_values"),
                kill_rows=extracted.get("kill_rows"),
            )
        except ValueError as exc:
            # An unusable table is an extraction failure, not a server fault.
            raise ExtractionError(f"Could not derive a report: {exc}") from exc
        return {
            "game": game,
            "stats": stats,
            "submitter_index": submitter_index,
            **report,
        }

    return {
        "game": game,
        "stats": None,
        "submitter_index": None,
        "player": extracted["player"],
        "kill_values": extracted["kill_values"],
        "kill_rows": extracted["kill_rows"],
        "enemy_deployed_values": extracted["enemy_deployed_values"],
        "total_killed": sum(extracted["kill_values"]),
        "total_deployed": sum(extracted["enemy_deployed_values"]),
    }
