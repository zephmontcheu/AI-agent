"""Étape 6 — Interface en ligne de commande (CLI) pour tester ta baseline v0.

Usage prévu une fois les étapes 1 à 5 implémentées :
  uv run python -m rag_sc26.cli ingest
  uv run python -m rag_sc26.cli ask "Quelle est la date limite de soumission ?"
"""

import argparse
from pathlib import Path
from dotenv import load_dotenv

from rag_sc26.config import Settings
from rag_sc26.ingest import load_pdfs
from rag_sc26.chunking import chunk_pages
from rag_sc26.index import index_chunks
from rag_sc26.retrieve import retrieve
from rag_sc26.generate import generate_answer
from rag_sc26.evaluate import judge_existing_report, run_evaluation
from rag_sc26.eval_dashboard import generate_eval_dashboard


def main() -> None:
    load_dotenv()
    settings = Settings()

    parser = argparse.ArgumentParser(description="Chatbot RAG SC26 — Baseline v0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("ingest", help="Extraire, découper et indexer les PDF SC26")

    ask_parser = subparsers.add_parser("ask", help="Poser une question au chatbot RAG")
    ask_parser.add_argument("question", type=str, help="Question à poser")
    ask_parser.add_argument("--top-k", type=int, default=settings.top_k)

    eval_parser = subparsers.add_parser("eval", help="Évaluer le RAG sur le Golden Dataset")
    eval_parser.add_argument("--version", type=str, default="v0", help="Nom de la version (ex: v0, v1)")
    eval_parser.add_argument("--top-k", type=int, default=settings.top_k)
    eval_parser.add_argument("--limit", type=int, default=None, help="Limiter aux N premières questions")
    eval_parser.add_argument("--no-judge", action="store_true", help="Désactiver le LLM-as-a-Judge (Retrieval seul)")
    eval_parser.add_argument("--from-report", type=Path, default=None, help="Re-juger un rapport JSON existant (ex: reports/eval_v0-no-judge.json)")
    eval_parser.add_argument("--open-dashboard", action="store_true", help="Ouvrir le dashboard HTML après génération")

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
    elif args.command == "eval":
        if args.from_report is not None and not args.no_judge:
            report, json_path, md_path = judge_existing_report(
                source_json=args.from_report,
                settings=settings,
                version=args.version,
            )
        else:
            report, json_path, md_path = run_evaluation(
                settings=settings,
                version=args.version,
                limit=args.limit,
                use_judge=not args.no_judge,
                top_k=args.top_k,
            )
        dashboard_path = generate_eval_dashboard(report, open_browser=args.open_dashboard)
        print(f"\nÉvaluation `{report.version}` terminée ({report.total_questions} questions).")
        print(f"- Rapport Markdown : {md_path}")
        print(f"- Rapport JSON     : {json_path}")
        print(f"- Dashboard HTML   : {dashboard_path}")
        print(f"- Résumé           : {report.summary}")


if __name__ == "__main__":
    main()
