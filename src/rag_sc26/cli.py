"""Étape 6 — Interface en ligne de commande (CLI) pour tester ta baseline v0.

Usage prévu une fois les étapes 1 à 5 implémentées :
  uv run python -m rag_sc26.cli ingest
  uv run python -m rag_sc26.cli ask "Quelle est la date limite de soumission ?"
"""

import argparse
from dotenv import load_dotenv

from rag_sc26.config import Settings
from rag_sc26.ingest import load_pdfs
from rag_sc26.chunking import chunk_pages
from rag_sc26.index import index_chunks
from rag_sc26.retrieve import retrieve
from rag_sc26.generate import generate_answer


def main() -> None:
    load_dotenv()
    settings = Settings()

    parser = argparse.ArgumentParser(description="Chatbot RAG SC26 — Baseline v0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("ingest", help="Extraire, découper et indexer les PDF SC26")

    ask_parser = subparsers.add_parser("ask", help="Poser une question au chatbot RAG")
    ask_parser.add_argument("question", type=str, help="Question à poser")
    ask_parser.add_argument("--top-k", type=int, default=settings.top_k)

    args = parser.parse_args()

    if args.command == "ingest":
        pages = load_pdfs(settings.pdfs_dir)
        chunks = chunk_pages(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
        count = index_chunks(chunks, settings)
        print(f"Ingestion terminée : {len(pages)} pages -> {count} chunks indexés.")
    elif args.command == "ask":
        chunks = retrieve(args.question, settings, top_k=args.top_k)
        trace = generate_answer(args.question, chunks, settings)
        print("\n=== Réponse ===\n")
        print(trace.answer)
        print(f"\n[Latence: {trace.latency_ms:.0f} ms | Chunks: {len(trace.retrieved_chunks)}]")


if __name__ == "__main__":
    main()
