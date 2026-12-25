"""Build the vector file for all chunks.

Run once per textbook and model:
    python -m querydesk.retrieval.build_embeddings --chunks PATH --model MODEL_NAME

The first run downloads the model, which needs internet access. Later runs
use the cached copy.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .embeddings import FastEmbedEmbedder, embed_chunks
from .store import load_chunks
from .vector_store import save_vectors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.retrieval.build_embeddings",
        description="Create embedding vectors for every chunk in chunks.json.",
    )
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/processed/sci/chunks.json"),
        help="Path to chunks.json (default: data/processed/sci/chunks.json)",
    )
    parser.add_argument("--model", required=True, help="fastembed model name to use")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output file (default: vectors.json next to chunks.json)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/model_cache"),
        help="Where downloaded models are stored (default: data/model_cache)",
    )
    parser.add_argument("--batch-size", type=int, default=32, help="Chunks per batch (default: 32)")
    args = parser.parse_args(argv)

    out_path = args.out or args.chunks.with_name("vectors.json")
    try:
        chunks = load_chunks(args.chunks)
        if not chunks:
            print("Error: chunks.json contains no chunks.", file=sys.stderr)
            return 1
        embedder = FastEmbedEmbedder(args.model, cache_dir=args.cache_dir)
        vectors = embed_chunks(chunks, embedder, batch_size=args.batch_size)
        save_vectors(out_path, args.model, [chunk.chunk_id for chunk in chunks], vectors)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(f"Embedded {len(chunks)} chunks with {args.model}")
    print(f"Vector length:  {len(vectors[0])}")
    print(f"Saved to:       {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
