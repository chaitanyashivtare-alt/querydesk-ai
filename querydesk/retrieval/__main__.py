"""Command line: ``python -m querydesk.retrieval "your question" [--mode MODE] [--top-k N]``.

Modes:
  bm25      keyword search only (no model needed)
  semantic  meaning-based search only (needs vectors.json)
  hybrid    both combined (needs vectors.json) [default]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .embeddings import FastEmbedEmbedder
from .search import MODES, retrieve
from .store import load_chunks
from .vector_store import load_vectors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.retrieval",
        description="Search ingested textbook chunks.",
    )
    parser.add_argument("query", help="The question or keywords to search for")
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/processed/sci/chunks.json"),
        help="Path to chunks.json (default: data/processed/sci/chunks.json)",
    )
    parser.add_argument(
        "--vectors",
        type=Path,
        default=Path("data/processed/sci/vectors_e5.json"),
        help="Path to vectors file (default: data/processed/sci/vectors_e5.json)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/model_cache"),
        help="Where the embedding model is stored (default: data/model_cache)",
    )
    parser.add_argument("--mode", choices=MODES, default="hybrid", help="Search mode (default: hybrid)")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results (default: 5)")
    args = parser.parse_args(argv)

    try:
        chunks = load_chunks(args.chunks)
        vectors_by_id = None
        embedder = None
        if args.mode != "bm25":
            if not args.vectors.is_file():
                raise FileNotFoundError(
                    f"{args.vectors} not found. Run build_embeddings first, or use --mode bm25."
                )
            model_name, vectors_by_id = load_vectors(args.vectors)
            embedder = FastEmbedEmbedder(model_name, cache_dir=args.cache_dir)
        hits = retrieve(
            args.query,
            chunks,
            mode=args.mode,
            top_k=args.top_k,
            vectors_by_id=vectors_by_id,
            embedder=embedder,
        )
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
            f"{rank}. score={hit.score:.3f}  page={chunk.page_number}  "
            f"lesson={lesson}{title}  chunk={chunk.chunk_id}"
        )
        print(f"   {' '.join(chunk.text.split())[:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
