"""Ask the textbook a question: python -m querydesk.answering "question" --model MODEL_NAME"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from querydesk.retrieval.embeddings import FastEmbedEmbedder
from querydesk.retrieval.search import retrieve
from querydesk.retrieval.store import load_chunks
from querydesk.retrieval.vector_store import load_vectors

from .answer import answer_question
from .ollama import LLMUnavailableError, OllamaLLM


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m querydesk.answering",
        description="Answer a question from the textbook, with page citations, using a local model.",
    )
    parser.add_argument("question", help="The student's question")
    parser.add_argument("--model", required=True, help="Ollama model name, for example llama3.2:3b")
    parser.add_argument(
        "--chunks",
        type=Path,
        default=Path("data/processed/sci/chunks.json"),
        help="Path to chunks.json",
    )
    parser.add_argument(
        "--vectors",
        type=Path,
        default=Path("data/processed/sci/vectors_e5.json"),
        help="Path to the vectors file",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/model_cache"),
        help="Where the embedding model is stored",
    )
    parser.add_argument("--top-k", type=int, default=5, help="Passages to give the model (default: 5)")
    args = parser.parse_args(argv)

    try:
        chunks = load_chunks(args.chunks)
        embedding_model, vectors_by_id = load_vectors(args.vectors)
        embedder = FastEmbedEmbedder(embedding_model, cache_dir=args.cache_dir)

        def search(question: str, top_k: int):
            return retrieve(
                question,
                chunks,
                mode="hybrid",
                top_k=top_k,
                vectors_by_id=vectors_by_id,
                embedder=embedder,
            )

        answer = answer_question(args.question, search, OllamaLLM(args.model), top_k=args.top_k)
    except (FileNotFoundError, ValueError, LLMUnavailableError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(answer.text)
    if answer.citations:
        print("\nSources:")
        for chunk in answer.citations:
            lesson = f"lesson {chunk.chapter_number}" if chunk.chapter_number else "lesson unknown"
            print(f"  - {lesson}, page {chunk.page_number}  ({chunk.chunk_id})")
    if answer.invalid_citations:
        print(f"\nNote: the model cited sources that do not exist: {answer.invalid_citations}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
