import base64
import json
import os
from io import BytesIO

from mistralai.client import Mistral
from PIL import Image

from .prompts import CLASSIFICATION_PROMPT, EXTRACTION_PROMPTS

CLASSIFICATION_MODEL = "mistral-medium-2508"
EXTRACTION_MODEL = "mistral-medium-2604"


class InvalidImageError(Exception):
    pass


class UnknownGameError(Exception):
    pass


class ExtractionError(Exception):
    pass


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
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def classify_game(client: Mistral, image_b64: str) -> str:
    """Identify which game a screenshot comes from.

    The name must be one of the EXTRACTION_PROMPTS keys, since it selects the
    prompt used for the extraction pass; anything else raises UnknownGameError.
    """
    response = client.chat.complete(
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
    if game not in EXTRACTION_PROMPTS:
        raise UnknownGameError(f"Unrecognized game classification: {game!r}")
    return game


def extract_results(client: Mistral, image_b64: str, game: str) -> dict:
    """Read the kill and enemy-deployed numbers off a screenshot.

    Returns "kill_values" and "enemy_deployed_values" as flat int lists, plus
    "kill_rows": the model's card grid exactly as it came back, empty slots
    included, so the page can lay the kills out in the screenshot's own rows.
    It is None for games that report kills as a flat list.

    The model's answer is passed through untouched apart from int coercion —
    when the numbers are wrong the fix belongs in prompts.py, so that a bad
    read stays visible instead of being quietly patched up here.

    Raises ExtractionError if the response lacks the fields the prompt asked for.
    """
    response = client.chat.complete(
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
    return {
        "kill_values": [int(v) for v in kill_values],
        "kill_rows": kill_rows,
        "enemy_deployed_values": [int(v) for v in enemy_deployed_values],
    }


def parse_image(data: bytes) -> dict:
    """Run the full read of one screenshot: classify the game, then extract.

    Two model calls. Returns the extracted values plus the game name and the
    two totals, shaped for the AnalysisResult columns.
    """
    client = get_client()
    image_b64 = image_to_png_b64(data)
    game = classify_game(client, image_b64)
    extracted = extract_results(client, image_b64, game)
    return {
        "game": game,
        "kill_values": extracted["kill_values"],
        "kill_rows": extracted["kill_rows"],
        "enemy_deployed_values": extracted["enemy_deployed_values"],
        "total_killed": sum(extracted["kill_values"]),
        "total_deployed": sum(extracted["enemy_deployed_values"]),
    }
