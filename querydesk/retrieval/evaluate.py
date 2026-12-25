"""Measure retrieval quality for each search mode.

A question counts as found when any of the top results is on one of its
expected pages. The score is found / answerable questions, often called
"recall at k".

    python -m querydesk.retrieval.evaluate --top-k 5
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from querydesk.ingestion.models import ChunkRecord

from .embeddings import Embedder, FastEmbedEmbedder
from .search import MODES, retrieve
from .store import load_chunks
from .vector_store import load_vectors


@dataclass(frozen=True)
class Question:
    question: str
    expected_pages: tuple[int, ...]  # physical PDF pages that answer it


def load_questions(path: Path) -> list[Question]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Question(item["question"], tuple(item["expected_pages"])) for item in data]


def evaluate_mode(
    questions: list[Question],
    chunks: list[ChunkRecord],
    mode: str,
    top_k: int,
    vectors_by_id: dict[str, list[float]] | None = None,
    embedder: Embedder | None = None,
) -> tuple[int, int, list[str]]:
    """Return ``(found, answerable, report_lines)`` for one search mode.

    Questions with no expected pages are skipped, so they don't count.
    """
    found = 0
    answerable = 0
    lines: list[str] = []
    for item in questions:
        if not item.expected_pages:
            continue
        answerable += 1
        hits = retrieve(
            item.question,
            chunks,
            mode=mode,
            top_k=top_k,
            vectors_by_id=vectors_by_id,
            embedder=embedder,
        )
        pages = [hit.chunk.page_number for hit in hits]
        is_found = any(page in item.expected_pages for page in pages)
        found += is_found
        status = "OK  " if is_found else "MISS"
        lines.append(
            f"  {status} {item.question}  expected={list(item.expected_pages)}  got={pages}"
        )
    return found, answerable, lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.retrieval.evaluate",
        description="Compare bm25, semantic and hybrid search on a set of questions.",
    )
    parser.add_argument("--questions", type=Path, default=Path("evaluation/questions.json"))
    parser.add_argument("--chunks", type=Path, default=Path("data/processed/sci/chunks.json"))
    parser.add_argument("--vectors", type=Path, default=Path("data/processed/sci/vectors_e5.json"))
    parser.add_argument("--cache-dir", type=Path, default=Path("data/model_cache"))
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)

    try:
        questions = load_questions(args.questions)
        chunks = load_chunks(args.chunks)
        vectors_by_id = None
        embedder = None
        if any(mode != "bm25" for mode in MODES):
            if not args.vectors.is_file():
                raise FileNotFoundError(f"{args.vectors} not found. Run build_embeddings first.")
            model_name, vectors_by_id = load_vectors(args.vectors)
            embedder = FastEmbedEmbedder(model_name, cache_dir=args.cache_dir)

        results = []
        for mode in MODES:
            found, answerable, lines = evaluate_mode(
                questions,
                chunks,
                mode,
                args.top_k,
                vectors_by_id=vectors_by_id if mode != "bm25" else None,
                embedder=embedder if mode != "bm25" else None,
            )
            results.append((mode, found, answerable, lines))
    except (FileNotFoundError, ValueError, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Top {args.top_k} results, {results[0][2]} questions with known answer pages\n")
    for mode, found, answerable, lines in results:
        share = found / answerable if answerable else 0.0
        print(f"{mode:9s} found {found}/{answerable}  ({share:.0%})")
        for line in lines:
            print(line)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
