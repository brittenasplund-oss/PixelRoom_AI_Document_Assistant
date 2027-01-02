from types import SimpleNamespace

import anthropic
import pytest

from assistant import ai
from assistant.components import response_sections, response_text
from assistant.documents import Document

DOCUMENT = Document("Avtal.pdf", "PDF document", "Swedish", "2", "3 KB", "Hyran är 8 450 kr.")
SECTIONS = {
    ai.SummaryResponse: ai.SummaryResponse(
        summary="S", key_points=["K"], recommendations=["R"], next_steps=["N1", "N2"]
    ),
    ai.ExplanationResponse: ai.ExplanationResponse(explanation="E", concepts=["C"], reason="W", examples=["X"]),
    ai.AnswerResponse: ai.AnswerResponse(answer="A", motivation="M"),
}


class FakeMessages:
    def __init__(self, stop_reason="end_turn"):
        self.stop_reason, self.calls = stop_reason, []

    def parse(self, **call):
        self.calls.append(call)
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=SECTIONS[call["output_format"]])

    def create(self, **call):
        self.calls.append(call)
        block = SimpleNamespace(type="text", text="Translated")
        return SimpleNamespace(stop_reason=self.stop_reason, content=[block])


@pytest.fixture
def messages(monkeypatch):
    fake = FakeMessages()
    monkeypatch.setattr(ai, "_create_client", lambda: SimpleNamespace(messages=fake))
    return fake


@pytest.mark.parametrize(
    ("action", "titles"),
    [
        ("Summarize", ["Sammanfattning", "Viktiga punkter", "Rekommendationer", "Nästa steg"]),
        ("Explain", ["Förklaring", "Begrepp", "Orsak", "Exempel"]),
        ("Translate", ["Translation"]),
        ("Ask Questions", ["Svar", "Motivering"]),
    ],
)
def test_every_action_has_its_own_sections(messages, action, titles):
    response = ai.run_request(DOCUMENT, ai.Request(action, "English"))
    assert [title for _, title, _ in response_sections(response)] == titles
    assert response.language == ("English" if action == "Translate" else "Swedish")
    assert ("1. N1\n2. N2" in response_text("Title", response)) == (action == "Summarize")
    assert len(messages.calls) == 1
    assert DOCUMENT.text in messages.calls[0]["messages"][0]["content"]


def test_empty_sections_are_not_shown():
    response = ai.Response(ai.SummaryResponse(summary="S", key_points=["K"], recommendations=[], next_steps=[]))
    assert [name for name, _, _ in response_sections(response)] == ["summary", "key_points"]


def test_text_version_does_not_repeat_its_title(messages):
    response = ai.run_request(DOCUMENT, ai.Request("Translate", "Danish"))
    text = response_text("Oversættelse: Avtal.pdf", response)
    assert text == "Oversættelse: Avtal.pdf\n\nTranslated\n"


@pytest.mark.parametrize("reason", ["max_tokens", "refusal"])
def test_cut_off_responses_are_not_shown(messages, reason):
    messages.stop_reason = reason
    with pytest.raises(ai.AIError):
        ai.run_request(DOCUMENT, ai.Request("Summarize"))


def test_missing_key_gives_a_clear_message(monkeypatch):
    monkeypatch.setattr(ai, "_setting", lambda name: "")
    with pytest.raises(ai.AIError, match="no_key"):
        ai.run_request(DOCUMENT, ai.Request("Summarize"))


def test_split_text_loses_no_words():
    text = "\n".join(f"Row {number} with some words" for number in range(500))
    chunks = ai.split_text(text, 200)
    assert max(map(len, chunks)) <= 200
    assert " ".join(chunks).split() == text.split()


def test_responses_follow_the_language_of_the_app(messages):
    response = ai.run_request(DOCUMENT, ai.Request("Explain", language="English"))
    assert [title for _, title, _ in response_sections(response)] == ["Explanation", "Terms", "Reason", "Examples"]
    assert "entirely in English" in messages.calls[0]["messages"][0]["content"]


@pytest.mark.parametrize(
    ("status", "message", "code"),
    [
        (400, "prompt is too long: 250000 tokens > 200000 maximum", "too_many_tokens"),
        (413, "Request too large", "too_many_tokens"),
        (400, "Something else", "failed"),
    ],
)
def test_too_many_tokens_has_its_own_message(messages, monkeypatch, status, message, code):
    reply = SimpleNamespace(status_code=status, request=None, headers={})
    error = anthropic.APIStatusError(message, response=reply, body=None)

    def refuse(**call):
        raise error

    monkeypatch.setattr(messages, "parse", refuse)
    with pytest.raises(ai.AIError, match=code):
        ai.run_request(DOCUMENT, ai.Request("Summarize"))
