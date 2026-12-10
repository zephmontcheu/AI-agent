"""Interface en ligne de commande (CLI) unifiée pour les versions v0, v1, ...

Exemples :
  uv run python -m rag_sc26.cli ingest --version v0
  uv run python -m rag_sc26.cli ingest --version v1
  uv run python -m rag_sc26.cli ask "Quelle est la date limite ?" --version v1
  uv run python -m rag_sc26.cli eval --version v1 --open-dashboard
"""

import argparse
from pathlib import Path
from dotenv import load_dotenv

from rag_sc26.config import get_settings
from rag_sc26.v0.ingest import load_pdfs
from rag_sc26.v1.ingest import load_pdfs_markdown
from rag_sc26.v0.chunking import chunk_pages
from rag_sc26.v2.chunking import chunk_pages_contextual
from rag_sc26.v0.index import index_chunks
from rag_sc26.v0.retrieve import retrieve
from rag_sc26.v3.retrieve import retrieve_hybrid
from rag_sc26.v4.rerank import retrieve_and_rerank
from rag_sc26.v0.generate import generate_answer
from rag_sc26.v5.generate import generate_answer_v5
from rag_sc26.evaluate import judge_existing_report, run_evaluation
from rag_sc26.eval_dashboard import generate_eval_dashboard


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Chatbot RAG SC26 — CLI multi-versions (v0, v1, ...)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Extraire, découper et indexer les PDF SC26")
    ingest_parser.add_argument("--version", type=str, default="v0", help="Preset de version (v0, v1, v2, ...)")
    ingest_parser.add_argument("--parser", choices=["raw", "markdown"], default=None, help="Surcharger l'extracteur PDF")
    ingest_parser.add_argument(
        "--chunker",
        choices=["fixed", "markdown_contextual"],
        default=None,
        help="Surcharger la stratégie de chunking",
    )
    ingest_parser.add_argument("--collection", type=str, default=None, help="Surcharger la collection ChromaDB")

    ask_parser = subparsers.add_parser("ask", help="Poser une question au chatbot RAG")
    ask_parser.add_argument("question", type=str, help="Question à poser")
    ask_parser.add_argument("--version", type=str, default="v0", help="Preset de version (v0, v1, ...)")
    ask_parser.add_argument("--top-k", type=int, default=None)
    ask_parser.add_argument("--collection", type=str, default=None)

    eval_parser = subparsers.add_parser("eval", help="Évaluer le RAG sur le Golden Dataset")
    eval_parser.add_argument("--version", type=str, default="v0", help="Nom/preset de la version (ex: v0, v1)")
    eval_parser.add_argument("--collection", type=str, default=None, help="Surcharger la collection ChromaDB")
    eval_parser.add_argument("--top-k", type=int, default=None)
    eval_parser.add_argument("--limit", type=int, default=None, help="Limiter aux N premières questions")
    eval_parser.add_argument("--no-judge", action="store_true", help="Désactiver le LLM-as-a-Judge (Retrieval seul)")
    eval_parser.add_argument("--from-report", type=Path, default=None, help="Re-juger un rapport JSON existant")
    eval_parser.add_argument("--open-dashboard", action="store_true", help="Ouvrir le dashboard HTML après génération")

    chat_parser = subparsers.add_parser("chat", help="Discuter en multi-tours avec l'Agent IA (#133)")
    chat_parser.add_argument("--version", type=str, default="v5", help="Preset sous-jacent (par défaut: v5)")
    chat_parser.add_argument("--max-steps", type=int, default=5, help="Nombre max d'appels d'outils par tour")

    args = parser.parse_args()
    settings = get_settings(args.version)

    updates: dict[str, object] = {}
    if getattr(args, "collection", None):
        updates["collection_name"] = args.collection
    if getattr(args, "parser", None):
        updates["parser"] = args.parser
    if getattr(args, "chunker", None):
        updates["chunking_strategy"] = args.chunker
    if updates:
        settings = settings.model_copy(update=updates)

    if args.command == "ingest":
        loader = load_pdfs_markdown if settings.parser == "markdown" else load_pdfs
        chunker = (
            chunk_pages_contextual
            if settings.chunking_strategy == "markdown_contextual"
            else chunk_pages
        )
        pages = loader(settings.pdfs_dir)
        chunks = chunker(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
        count = index_chunks(chunks, settings)
        print(
            f"Ingestion `{settings.version}` (parser={settings.parser}, chunker={settings.chunking_strategy}) "
            f"terminée dans `{settings.collection_name}` : {len(pages)} pages -> {count} chunks indexés."
        )
    elif args.command == "ask":
        top_k = args.top_k or settings.top_k
        if getattr(settings, "reranker_strategy", "none") != "none":
            retriever = retrieve_and_rerank
        elif getattr(settings, "retrieval_strategy", "dense") == "hybrid_rrf":
            retriever = retrieve_hybrid
        else:
            retriever = retrieve
        chunks = retriever(args.question, settings, top_k=top_k)
        generator = (
            generate_answer_v5
            if getattr(settings, "generation_strategy", "baseline") == "strict_citations"
            else generate_answer
        )
        trace = generator(args.question, chunks, settings)
        print("\n=== Réponse ===\n")
        print(trace.answer)
        print(f"\n[Version: {settings.version} | Latence: {trace.latency_ms:.0f} ms | Chunks: {len(trace.retrieved_chunks)}]")
    elif args.command == "eval":
        top_k = args.top_k or settings.top_k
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
                top_k=top_k,
            )
        dashboard_path = generate_eval_dashboard(report, open_browser=args.open_dashboard)
        print(f"\nÉvaluation `{report.version}` terminée ({report.total_questions} questions).")
        print(f"- Collection       : {settings.collection_name}")
        print(f"- Rapport Markdown : {md_path}")
        print(f"- Rapport JSON     : {json_path}")
        print(f"- Dashboard HTML   : {dashboard_path}")
        print(f"- Résumé           : {report.summary}")
    elif args.command == "chat":
        from rag_sc26.agent.loop import AgentSession

        session = AgentSession(settings=settings, max_steps=args.max_steps)
        print(f"Agent IA SC26 prêt (base={settings.version}, collection={settings.collection_name}). Tape 'exit' pour quitter.\n")
        while True:
            try:
                user_q = input("Toi > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nAu revoir !")
                break
            if not user_q or user_q.lower() in {"exit", "quit", "q"}:
                break
            trace = session.ask(user_q)
            for tc in trace.tool_calls:
                print(f"  [outil #{tc.step}] {tc.tool_name}({tc.args})")
            print(f"\nAgent > {trace.answer}\n  ({trace.latency_ms:.0f} ms | {len(trace.tool_calls)} outil(s))\n")


if __name__ == "__main__":
    main()
