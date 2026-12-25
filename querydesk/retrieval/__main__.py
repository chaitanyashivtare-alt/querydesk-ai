"""Command line: ``python -m querydesk.retrieval "your question" [--chunks PATH] [--top-k N]``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .bm25 import BM25Index
from .store import load_chunks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.retrieval",
        description="Search ingested textbook chunks with BM25 keyword search.",
    )
    parser.add_argument("query", help="The question or keywords to search for")
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/processed/sci/chunks.json"),
        help="Path to chunks.json (default: data/processed/sci/chunks.json)",
    )
    parser.add_argument("--top-k", type=int, default=5, help="Number of results (default: 5)")
    args = parser.parse_args(argv)

    try:
        index = BM25Index(load_chunks(args.chunks))
        hits = index.search(args.query, top_k=args.top_k)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if not hits:
        print("No matching chunks found.")
        return 0

    for rank, hit in enumerate(hits, start=1):
        chunk = hit.chunk
        lesson = chunk.chapter_number or "-"
        title = f" {chunk.chapter_title}" if chunk.chapter_title else ""
        print(
            f"{rank}. score={hit.score:.2f}  page={chunk.page_number}  "
            f"lesson={lesson}{title}  chunk={chunk.chunk_id}"
        )
        print(f"   {' '.join(chunk.text.split())[:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
