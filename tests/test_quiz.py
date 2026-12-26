import json
import random

import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.quiz.generate import (
    QuizQuestion,
    build_quiz_prompt,
    generate_quiz,
    parse_quiz_reply,
    select_passages,
    shuffle_options,
)


def make_chunk(page: int, index: int = 0, lesson: str | None = "2", text: str | None = None) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"sci-p{page:03d}-c{index:02d}",
        source="sci.pdf",
        chapter_number=lesson,
        chapter_title="Periodic Classification of Elements" if lesson else None,
        page_number=page,
        chunk_index=index,
        text=text or f"Passage text on page {page}.",
    )


def passages_for_test(count: int = 3) -> list[ChunkRecord]:
    return [make_chunk(page=20 + i) for i in range(count)]


def item(**overrides) -> dict:
    data = {
        "question": "What did Mendeleev arrange the elements by?",
        "options": ["Atomic mass", "Colour", "Density", "Melting point"],
        "correct_index": 0,
        "passage": 1,
    }
    data.update(overrides)
    return data


class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


# --- select_passages ---------------------------------------------------------


def test_select_passages_keeps_only_the_requested_lesson():
    chunks = [make_chunk(20, lesson="1"), make_chunk(21, lesson="2"), make_chunk(22, lesson="2")]
    selected = select_passages(chunks, "2")
    assert [chunk.page_number for chunk in selected] == [21, 22]


def test_select_passages_is_in_reading_order():
    chunks = [make_chunk(23, 0), make_chunk(21, 1), make_chunk(21, 0)]
    selected = select_passages(chunks, "2")
    assert [(c.page_number, c.chunk_index) for c in selected] == [(21, 0), (21, 1), (23, 0)]


def test_select_passages_spreads_a_long_lesson_evenly():
    chunks = [make_chunk(page=p) for p in range(20, 60)]
    selected = select_passages(chunks, "2", max_passages=4)
    pages = [chunk.page_number for chunk in selected]
    assert len(pages) == 4
    assert pages[0] == 20
    assert pages == [20, 30, 40, 50]  # spread across the whole lesson, not just the start


def test_select_passages_raises_for_unknown_lesson():
    with pytest.raises(ValueError):
        select_passages([make_chunk(20)], "9")


def test_select_passages_rejects_zero_max():
    with pytest.raises(ValueError):
        select_passages([make_chunk(20)], "2", max_passages=0)


# --- prompt ------------------------------------------------------------------


def test_prompt_numbers_passages_and_asks_for_count():
    prompt = build_quiz_prompt(passages_for_test(2), count=5)
    assert "[Passage 1] (page 20)" in prompt
    assert "[Passage 2] (page 21)" in prompt
    assert "exactly 5 questions" in prompt
    assert "outside knowledge" in prompt
    assert "topic title" in prompt
    assert "wording or a fact stated in the passage" in prompt


# --- parse_quiz_reply --------------------------------------------------------


def test_valid_reply_becomes_question_with_source_page():
    reply = json.dumps([item(passage=2)])
    questions = parse_quiz_reply(reply, passages_for_test(3))
    assert len(questions) == 1
    assert questions[0].page_number == 21
    assert questions[0].lesson_number == "2"
    assert questions[0].correct_index == 0


def test_reply_with_surrounding_text_is_accepted():
    reply = "Here are your questions:\n" + json.dumps([item()]) + "\nHope this helps."
    assert len(parse_quiz_reply(reply, passages_for_test())) == 1


def test_malformed_json_returns_nothing():
    assert parse_quiz_reply("[{not json", passages_for_test()) == []


def test_reply_without_list_returns_nothing():
    assert parse_quiz_reply("I cannot help with that.", passages_for_test()) == []


def test_json_that_is_not_a_list_returns_nothing():
    assert parse_quiz_reply('{"question": "x"}', passages_for_test()) == []


@pytest.mark.parametrize(
    "bad_item",
    [
        item(options=["A", "B", "C"]),  # only three options
        item(options=["A", "B", "C", "D", "E"]),  # five options
        item(options=["Same", "same", "C", "D"]),  # duplicate after case folding
        item(options=["A", "", "C", "D"]),  # empty option
        item(correct_index=4),  # out of range
        item(correct_index=-1),
        item(correct_index=True),  # bool is not a valid index
        item(correct_index="0"),  # string, not int
        item(passage=0),  # passage out of range
        item(passage=99),
        item(passage=True),
        item(question="   "),  # blank question
        item(question=None),
        "not a dict",
    ],
)
def test_invalid_items_are_dropped(bad_item):
    assert parse_quiz_reply(json.dumps([bad_item]), passages_for_test()) == []


def test_invalid_items_are_dropped_but_valid_ones_kept():
    reply = json.dumps([item(correct_index=9), item(question="Second question?")])
    questions = parse_quiz_reply(reply, passages_for_test())
    assert [q.question for q in questions] == ["Second question?"]


# --- shuffle_options ---------------------------------------------------------


def test_shuffle_keeps_the_correct_answer_text():
    original = QuizQuestion(
        question="Q?",
        options=("right", "w1", "w2", "w3"),
        correct_index=0,
        lesson_number="2",
        page_number=20,
    )
    for seed in range(20):
        shuffled = shuffle_options(original, random.Random(seed))
        assert shuffled.options[shuffled.correct_index] == "right"
        assert sorted(shuffled.options) == sorted(original.options)


# --- generate_quiz end to end ------------------------------------------------


def test_generate_quiz_uses_model_and_returns_valid_questions():
    chunks = [make_chunk(page=p) for p in (20, 21, 22)]
    llm = FakeLLM(json.dumps([item(passage=1), item(question="Second?", passage=3, correct_index=9)]))
    questions = generate_quiz(chunks, "2", llm, count=5, rng=random.Random(1))
    assert len(llm.prompts) == 1
    assert len(questions) == 1
    assert questions[0].page_number == 20


def test_generate_quiz_respects_count():
    chunks = [make_chunk(page=20)]
    llm = FakeLLM(json.dumps([item(question=f"Q{i}?") for i in range(5)]))
    questions = generate_quiz(chunks, "2", llm, count=2, rng=random.Random(1))
    assert len(questions) == 2


def test_generate_quiz_returns_empty_list_when_model_output_is_unusable():
    llm = FakeLLM("sorry, no JSON here")
    assert generate_quiz([make_chunk(page=20)], "2", llm) == []


def test_generate_quiz_raises_for_lesson_without_passages():
    llm = FakeLLM(json.dumps([item()]))
    with pytest.raises(ValueError):
        generate_quiz([make_chunk(page=20)], "9", llm)
    assert llm.prompts == []


class FakeJsonLLM(FakeLLM):
    def __init__(self, reply: str) -> None:
        super().__init__(reply)
        self.json_prompts: list[str] = []

    def generate_json(self, prompt: str) -> str:
        self.json_prompts.append(prompt)
        return self.reply


def test_generate_quiz_uses_json_mode_when_available():
    llm = FakeJsonLLM(json.dumps([item()]))
    questions = generate_quiz([make_chunk(page=20)], "2", llm, rng=random.Random(1))
    assert len(questions) == 1
    assert len(llm.json_prompts) == 1
    assert llm.prompts == []


def test_reply_wrapped_in_object_is_accepted():
    reply = json.dumps({"questions": [item()]})
    assert len(parse_quiz_reply(reply, passages_for_test())) == 1


def test_single_question_object_is_accepted():
    reply = json.dumps(item())  # one object, not a list
    assert len(parse_quiz_reply(reply, passages_for_test())) == 1


def test_option_that_repeats_the_question_is_dropped():
    bad = item(question="Atomic mass", options=["Atomic mass", "Colour", "Density", "Melting point"])
    assert parse_quiz_reply(json.dumps([bad]), passages_for_test()) == []
