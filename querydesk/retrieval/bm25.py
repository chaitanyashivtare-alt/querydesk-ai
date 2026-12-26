"""BM25 keyword search over chunks.

BM25 scores a chunk higher when it contains the query's words, when it
contains them more often, and when those words are rare across all chunks.
It needs no training and no extra library, so it is a good first search
method and a baseline to compare embeddings against later.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable

from querydesk.ingestion.models import ChunkRecord

# \w does not include Devanagari vowel signs, so Marathi words would be broken into
# fragments. The Devanagari block is added, except the danda marks (U+0964, U+0965).
_WORD = re.compile(r"[\w\u0900-\u0963\u0966-\u097F]+")


def tokenize(text: str) -> list[str]:
    """Lowercase the text and split it into words. Punctuation is dropped."""
    return _WORD.findall(text.lower())


@dataclass(frozen=True)
class SearchHit:
    chunk: ChunkRecord
    score: float


class BM25Index:
    """An inverted index: for each word, the list of chunks that contain it.

    ``k1`` controls how quickly repeated words stop adding to the score.
    ``b`` controls how much long chunks are penalised (0 = no penalty, 1 = full).
    """

    def __init__(self, chunks: Iterable[ChunkRecord], k1: float = 1.5, b: float = 0.75) -> None:
        if k1 < 0:
            raise ValueError("k1 must be >= 0")
        if not 0 <= b <= 1:
            raise ValueError("b must be between 0 and 1")

        self._chunks = list(chunks)
        self._k1 = k1
        self._b = b
        self._doc_lengths: list[int] = []
        self._postings: dict[str, list[tuple[int, int]]] = defaultdict(list)

        for doc_index, chunk in enumerate(self._chunks):
            counts = Counter(tokenize(chunk.text))
            self._doc_lengths.append(sum(counts.values()))
            for term, term_frequency in counts.items():
                self._postings[term].append((doc_index, term_frequency))

        total = len(self._chunks)
        self._avg_length = sum(self._doc_lengths) / total if total else 0.0
        # Rare words get a high weight; words in almost every chunk get a low one.
        self._idf = {
            term: math.log((total - len(postings) + 0.5) / (len(postings) + 0.5) + 1)
            for term, postings in self._postings.items()
        }

    def search(self, query: str, top_k: int = 5) -> list[SearchHit]:
        """Return up to ``top_k`` chunks with a score above zero, best first."""
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        scores: dict[int, float] = defaultdict(float)
        # set(): a word repeated in the question is counted once.
        for term in set(tokenize(query)):
            postings = self._postings.get(term)
            if not postings:
                continue
            idf = self._idf[term]
            for doc_index, term_frequency in postings:
                length_ratio = (
                    self._doc_lengths[doc_index] / self._avg_length if self._avg_length else 1.0
                )
                norm = 1 - self._b + self._b * length_ratio
                scores[doc_index] += idf * term_frequency * (self._k1 + 1) / (
                    term_frequency + self._k1 * norm
                )

        # Sort by score, then by position, so ties always come out the same way.
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:top_k]
        return [SearchHit(chunk=self._chunks[index], score=score) for index, score in ranked]
