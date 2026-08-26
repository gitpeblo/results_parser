"""What happens when the reading service itself fails.

A provider outage is neither a bad upload nor a bad prompt, and the page has to be able
to say so: these check that the SDK's own failures come back named, so /analyze can
answer 503 with a readable detail instead of an unhandled 500 whose body is not JSON.
"""

import httpx
import pytest
from mistralai.client.errors.mistralerror import MistralError

from app.ocr import ModelUnavailableError, _complete


class FakeChat:
    def __init__(self, error):
        self.error = error

    def complete(self, **kwargs):
        raise self.error


class FakeClient:
    def __init__(self, error):
        self.chat = FakeChat(error)


def response(status: int, body: str = "") -> httpx.Response:
    return httpx.Response(
        status, text=body, request=httpx.Request("POST", "https://api.mistral.ai/v1/chat")
    )


# 522 is the one seen in the wild: Cloudflare could not reach the origin at all.
@pytest.mark.parametrize(
    "status,expected",
    [
        (522, "unreachable"),
        (500, "unreachable"),
        (429, "rate limit"),
        (401, "API key was refused"),
        (403, "may not use this model"),
    ],
)
def test_a_provider_failure_is_named_with_its_reason(status, expected):
    client = FakeClient(MistralError("API error occurred", response(status, "{}")))
    with pytest.raises(ModelUnavailableError) as raised:
        _complete(client, model="m", messages=[])
    assert str(status) in str(raised.value)
    assert expected in str(raised.value)
    # Nothing is written before the read, and the message says so.
    assert "nothing was stored" in str(raised.value)


def test_a_connection_that_never_lands_is_named_too():
    client = FakeClient(httpx.ConnectTimeout("timed out"))
    with pytest.raises(ModelUnavailableError) as raised:
        _complete(client, model="m", messages=[])
    assert "could not be reached" in str(raised.value)
    assert "ConnectTimeout" in str(raised.value)


def test_an_answer_passes_straight_through():
    class Answering:
        class chat:
            @staticmethod
            def complete(**kwargs):
                return "the answer"

    assert _complete(Answering(), model="m", messages=[]) == "the answer"


# A recognised game with no prompt of its own: the reader says which game it is rather
# than handing the panel to a neighbouring game's prompt.
def test_a_recognised_but_unreadable_game_is_refused_by_name(monkeypatch):
    from app import ocr

    class Answer:
        class Message:
            content = "Rome 2 Total War"
        message = Message()

    class Reply:
        choices = [Answer()]

    monkeypatch.setattr(ocr, "_complete", lambda client, **kwargs: Reply())
    with pytest.raises(ocr.UnknownGameError) as raised:
        ocr.classify_game(object(), "")
    assert "Rome 2" in str(raised.value)
    assert "no prompt" in str(raised.value)


def test_a_panel_from_no_known_game_is_refused_too(monkeypatch):
    from app import ocr

    class Answer:
        class Message:
            content = "Unknown"
        message = Message()

    class Reply:
        choices = [Answer()]

    monkeypatch.setattr(ocr, "_complete", lambda client, **kwargs: Reply())
    with pytest.raises(ocr.UnknownGameError) as raised:
        ocr.classify_game(object(), "")
    assert "does not match any of the games" in str(raised.value)
