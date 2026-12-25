import json
from pathlib import Path

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.evaluate import Question, evaluate_mode, load_questions


def make_chunk(number: int, page: int, text: str) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"doc-p{page:03d}-c{number:02d}",
        source="doc.pdf",
        chapter_number="1",
        chapter_title="Title",
        page_number=page,
        chunk_index=number,
        text=text,
    )


CHUNKS = [
    make_chunk(1, 1, "newlands law of octaves"),
    make_chunk(2, 2, "kinetic energy of a moving body"),
]


def test_question_is_found_when_expected_page_is_in_top_results():
    questions = [Question("newlands law", (1,))]
    found, answerable, lines = evaluate_mode(questions, CHUNKS, "bm25", top_k=5)
    assert (found, answerable) == (1, 1)
    assert lines[0].startswith("  OK")


def test_question_is_missed_when_expected_page_is_not_retrieved():
    questions = [Question("kinetic energy", (9,))]
    found, answerable, lines = evaluate_mode(questions, CHUNKS, "bm25", top_k=5)
    assert (found, answerable) == (0, 1)
    assert lines[0].startswith("  MISS")


def test_questions_without_expected_pages_are_skipped():
    questions = [Question("newlands law", (1,)), Question("anything", ())]
    found, answerable, _ = evaluate_mode(questions, CHUNKS, "bm25", top_k=5)
    assert (found, answerable) == (1, 1)


def test_load_questions_reads_the_json_file(tmp_path: Path):
    path = tmp_path / "questions.json"
    path.write_text(json.dumps([{"question": "What is X?", "expected_pages": [4, 5]}]), encoding="utf-8")
    assert load_questions(path) == [Question("What is X?", (4, 5))]


def test_shipped_question_file_is_valid():
    questions = load_questions(Path("evaluation/questions.json"))
    assert len(questions) >= 10
    assert all(item.expected_pages for item in questions)


def test_paraphrased_question_file_is_valid():
    questions = load_questions(Path("evaluation/questions_paraphrased.json"))
    assert len(questions) >= 10
    assert all(item.expected_pages for item in questions)
