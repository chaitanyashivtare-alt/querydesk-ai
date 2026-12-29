"""Match a student's question to the closest FAQ question and return that FAQ's answer.

Steps:
1. Preprocess each question with NLTK: lowercase, remove stopwords, stem.
2. Weight the words with TF-IDF, so common words count less.
3. Compare the student's question with every FAQ question using cosine similarity.
4. Return the stored answer of the best match, but only if the score is high enough.
   Otherwise the bot says it has no FAQ for that question.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from querydesk.retrieval.semantic import cosine_similarity

DEFAULT_THRESHOLD = 0.3
_WORD = re.compile(r"[a-z0-9]+")
_LESSON = re.compile(r"^Lesson\s+(\d+)\s*:\s*(.+)$")

Preprocess = Callable[[str], list[str]]


@dataclass(frozen=True)
class Faq:
    faq_id: str
    question: str
    answer: str
    page_number: int | None
    lesson_number: str | None = None
    lesson_title: str | None = None


@dataclass(frozen=True)
class FaqMatch:
    faq: Faq
    score: float


# Words that mean the same thing as an FAQ word. Applied to questions and FAQs alike.
SYNONYMS = {
    "speed": "velocity",
    "join": "combination",
    "combine": "combination",
    "break": "decomposition",
    "breaks": "decomposition",
    "melt": "fusion",
    "melts": "fusion",
}


def apply_synonyms(words: list[str]) -> list[str]:
    return [SYNONYMS.get(word, word) for word in words]


class NltkPreprocessor:
    """Lowercase, remove English stopwords, lemmatise, and map synonyms, using NLTK.

    Lemmatising keeps "physics" and "physical" apart, which stemming does not.
    Needs these NLTK data packages once:
        python -m nltk.downloader stopwords wordnet
    """

    def __init__(self) -> None:
        try:
            from nltk.corpus import stopwords
            from nltk.stem import WordNetLemmatizer
        except ImportError as error:
            raise RuntimeError("NLTK is not installed. Run: python -m pip install nltk") from error
        try:
            self._stopwords = set(stopwords.words("english"))
        except LookupError as error:
            raise RuntimeError(
                "NLTK stopwords are missing. Run: python -m nltk.downloader stopwords wordnet"
            ) from error
        try:
            self._lemmatize = WordNetLemmatizer().lemmatize
            self._lemmatize("tests")
        except LookupError as error:
            raise RuntimeError(
                "NLTK wordnet data is missing. Run: python -m nltk.downloader wordnet"
            ) from error

    def __call__(self, text: str) -> list[str]:
        words = _WORD.findall(text.lower())
        kept = [self._lemmatize(word) for word in words if word not in self._stopwords]
        return apply_synonyms(kept)


def _parse_lesson(text: str) -> tuple[str | None, str | None]:
    match = _LESSON.match(text.strip())
    if match is None:
        return None, None
    return match.group(1), match.group(2).strip()


def load_faqs(path: str | Path) -> list[Faq]:
    """Read a JSON list of {"question", "answer", "page", "lesson"} objects.

    "page" is optional. "lesson" looks like "Lesson 4: Effects of electric current".
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("the FAQ file must be a non-empty JSON list")
    faqs: list[Faq] = []
    for number, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"FAQ {number} must be an object")
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        if not question or not answer:
            raise ValueError(f"FAQ {number} needs both a question and an answer")
        page = item.get("page")
        lesson_number, lesson_title = _parse_lesson(str(item.get("lesson", "")))
        faqs.append(
            Faq(
                faq_id=f"faq-{number:03d}",
                question=question,
                answer=answer,
                page_number=page if isinstance(page, int) else None,
                lesson_number=lesson_number,
                lesson_title=lesson_title,
            )
        )
    return faqs


class FaqIndex:
    """TF-IDF vectors for the FAQ questions, compared with cosine similarity."""

    def __init__(
        self,
        faqs: list[Faq],
        preprocess: Preprocess | None = None,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> None:
        if not faqs:
            raise ValueError("at least one FAQ is needed")
        self._faqs = list(faqs)
        self._preprocess = preprocess or NltkPreprocessor()
        self._threshold = threshold

        documents = [self._preprocess(faq.question) for faq in self._faqs]
        self._vocabulary = sorted({word for words in documents for word in words})
        self._position = {word: index for index, word in enumerate(self._vocabulary)}
        in_how_many = Counter(word for words in documents for word in set(words))
        count = len(documents)
        self._idf = [
            math.log((1 + count) / (1 + in_how_many[word])) + 1 for word in self._vocabulary
        ]
        self._vectors = [self._weigh(words) for words in documents]

    def _weigh(self, words: list[str]) -> list[float]:
        counts = Counter(word for word in words if word in self._position)
        vector = [0.0] * len(self._vocabulary)
        for word, times in counts.items():
            position = self._position[word]
            vector[position] = times * self._idf[position]
        return vector

    def best(self, question: str) -> FaqMatch | None:
        """Return the closest FAQ, or None if no FAQ is similar enough."""
        query = self._weigh(self._preprocess(question))
        if not any(query):
            return None
        scores = [cosine_similarity(query, vector) for vector in self._vectors]
        best_index = max(range(len(scores)), key=scores.__getitem__)
        if scores[best_index] < self._threshold:
            return None
        return FaqMatch(faq=self._faqs[best_index], score=round(scores[best_index], 3))
