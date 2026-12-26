from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.bm25 import SearchHit
from querydesk.answering.answer import FALLBACK_TEXT, answer_question, parse_citations
from querydesk.answering.prompt import NOT_IN_TEXTBOOK, build_prompt


def make_chunk(number: int, page: int, text: str) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"doc-p{page:03d}-c{number:02d}",
        source="doc.pdf",
        chapter_number="2",
        chapter_title="Periodic Classification of Element",
        page_number=page,
        chunk_index=number,
        text=text,
    )


CHUNKS = [
    make_chunk(1, 27, "Mendeleev arranged the elements by their atomic mass."),
    make_chunk(2, 30, "The modern periodic law says properties depend on atomic number."),
]


def make_search(chunks):
    """A fake search that returns the given chunks, best first, limited to top_k."""
    return lambda question, top_k: [SearchHit(chunk=c, score=1.0) for c in chunks[:top_k]]


class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


def test_no_retrieved_passages_gives_fallback_without_calling_the_model():
    llm = FakeLLM("should not be used [S1]")
    answer = answer_question("anything", make_search([]), llm)

    assert answer.found is False
    assert answer.text == FALLBACK_TEXT
    assert llm.prompts == []


def test_cited_answer_is_found_and_keeps_page_metadata():
    llm = FakeLLM("Mendeleev arranged elements by atomic mass [S1].")
    answer = answer_question("How were elements arranged?", make_search(CHUNKS), llm)

    assert answer.found is True
    assert answer.citations[0].page_number == 27
    assert answer.citations[0].chapter_number == "2"


def test_not_in_textbook_reply_gives_fallback():
    answer = answer_question("capital of France?", make_search(CHUNKS), FakeLLM(NOT_IN_TEXTBOOK))

    assert answer.found is False
    assert answer.text == FALLBACK_TEXT


def test_answer_without_any_citation_is_rejected():
    answer = answer_question("q", make_search(CHUNKS), FakeLLM("Elements are arranged by mass."))

    assert answer.found is False
    assert answer.text == FALLBACK_TEXT


def test_out_of_range_citation_is_reported_and_ignored():
    answer = answer_question("q", make_search(CHUNKS), FakeLLM("Fact one [S1] and [S7]."))

    assert answer.found is True
    assert answer.invalid_citations == [7]
    assert len(answer.citations) == 1


def test_repeated_citation_is_listed_once():
    answer = answer_question("q", make_search(CHUNKS), FakeLLM("A [S1]. B [S1]."))

    assert len(answer.citations) == 1


def test_prompt_contains_question_and_labelled_sources():
    llm = FakeLLM(NOT_IN_TEXTBOOK)
    answer_question("How were elements arranged?", make_search(CHUNKS), llm)

    prompt = llm.prompts[0]
    assert "[S1] (lesson 2, page 27)" in prompt
    assert "Mendeleev" in prompt
    assert "Student's question: How were elements arranged?" in prompt


def test_top_k_limits_the_passages_sent_to_the_model():
    llm = FakeLLM(NOT_IN_TEXTBOOK)
    answer_question("q", make_search(CHUNKS), llm, top_k=1)

    assert "[S2]" not in llm.prompts[0]


def test_parse_citations_separates_valid_and_invalid_numbers():
    assert parse_citations("[S2] [S2] [S0] [S5]", 2) == ([2], [0, 5])


def test_english_question_gets_english_instruction():
    from querydesk.answering.prompt import answer_language

    assert answer_language("What is an ellipse?") == "Write the answer in English."


def test_marathi_question_gets_marathi_instruction():
    from querydesk.answering.prompt import answer_language

    assert answer_language("आधुनिक इतिहासलेखन म्हणजे काय?") == "Write the answer in Marathi."
