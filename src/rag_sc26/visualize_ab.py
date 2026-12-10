"""Visualiseurs comparatifs A/B pour la tâche #132 (v0 -> v5)."""

from __future__ import annotations

import json
import re
import time
import traceback
from collections.abc import Callable
from pathlib import Path

from rag_sc26.config import Settings
from rag_sc26.models import DocumentPage
from rag_sc26.visualize import REPORTS_DIR, open_in_browser

_HEADING_RE = re.compile(r"^\s*#{1,6}\s+\S", re.MULTILINE)
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*\|", re.MULTILINE)


def _count_md_features(text: str) -> tuple[int, int]:
    """Retourne (nb_titres_markdown, nb_tableaux_markdown) dans un texte."""
    headings = len(_HEADING_RE.findall(text))
    tables = len(_TABLE_SEP_RE.findall(text))
    return headings, tables


def _run_v1_checks(
    v0_pages: list[DocumentPage],
    v1_pages: list[DocumentPage] | None,
    v1_headings: int,
    v1_tables: int,
    error: Exception | None,
) -> list[dict]:
    if error is not None or v1_pages is None:
        return [
            {"label": "Fonction load_pdfs_markdown() implémentée", "ok": False, "detail": str(error) if error else "Aucune donnée"},
            {"label": "Alignement des pages v0 vs v1", "ok": False, "detail": "En attente"},
            {"label": "Structure Markdown détectée (# / tableaux)", "ok": False, "detail": "En attente"},
            {"label": "Aucune page vide retournée", "ok": False, "detail": "En attente"},
        ]

    v0_keys = {(p.source, p.page) for p in v0_pages}
    v1_keys = {(p.source, p.page) for p in v1_pages}
    overlap_keys = v0_keys & v1_keys
    align_ratio = (len(overlap_keys) / len(v0_keys)) if v0_keys else 0.0
    empty_v1 = [p for p in v1_pages if not p.text.strip()]

    return [
        {
            "label": "Fonction load_pdfs_markdown() implémentée",
            "ok": len(v1_pages) > 0,
            "detail": f"{len(v1_pages)} pages extraites en Markdown",
        },
        {
            "label": "Alignement des pages v0 vs v1",
            "ok": align_ratio >= 0.9,
            "detail": f"{len(overlap_keys)}/{len(v0_keys)} pages alignées ({align_ratio * 100:.1f} %)",
        },
        {
            "label": "Structure Markdown détectée (# / tableaux)",
            "ok": (v1_headings + v1_tables) > 0,
            "detail": f"{v1_headings} titres (#) · {v1_tables} tableaux Markdown",
        },
        {
            "label": "Aucune page vide retournée",
            "ok": len(empty_v1) == 0,
            "detail": "OK" if not empty_v1 else f"{len(empty_v1)} page(s) vide(s)",
        },
    ]


def visualize_v1_parsing(
    load_v0_fn: Callable[[Path], list[DocumentPage]],
    load_v1_fn: Callable[[Path], list[DocumentPage]],
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Compare v0 (PyMuPDF brut) vs v1 (pymupdf4llm Markdown) page par page et ouvre le HTML."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    v0_pages = load_v0_fn(settings.pdfs_dir)
    t_v0 = round(time.perf_counter() - t0, 2)

    v1_pages: list[DocumentPage] | None = None
    error: Exception | None = None
    error_tb = ""
    t1 = time.perf_counter()
    try:
        v1_pages = load_v1_fn(settings.pdfs_dir)
    except Exception as exc:
        error = exc
        error_tb = traceback.format_exc()
    t_v1 = round(time.perf_counter() - t1, 2)

    v0_map = {(p.source, p.page): p.text for p in v0_pages}
    v1_map = {(p.source, p.page): p.text for p in (v1_pages or [])}

    all_sources = sorted({p.source for p in v0_pages} | {p.source for p in (v1_pages or [])})

    v0_headings_total = v0_tables_total = 0
    v1_headings_total = v1_tables_total = 0

    pdfs_data = []
    for src in all_sources:
        page_nums = sorted({pg for s, pg in (set(v0_map) | set(v1_map)) if s == src})
        pages_payload = []
        src_v1_tables = 0
        for pg in page_nums:
            txt0 = v0_map.get((src, pg), "")
            txt1 = v1_map.get((src, pg), "")
            h0, tb0 = _count_md_features(txt0)
            h1, tb1 = _count_md_features(txt1)
            v0_headings_total += h0
            v0_tables_total += tb0
            v1_headings_total += h1
            v1_tables_total += tb1
            src_v1_tables += tb1
            pages_payload.append(
                {
                    "page": pg,
                    "v0_text": txt0,
                    "v1_text": txt1,
                    "v0_chars": len(txt0),
                    "v1_chars": len(txt1),
                    "v1_headings": h1,
                    "v1_tables": tb1,
                }
            )
        pdfs_data.append(
            {
                "name": src,
                "pages_count": len(pages_payload),
                "v1_tables": src_v1_tables,
                "pages": pages_payload,
            }
        )

    checks = _run_v1_checks(v0_pages, v1_pages, v1_headings_total, v1_tables_total, error)

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": {
            "v0_pages": len(v0_pages),
            "v1_pages": len(v1_pages or []),
            "v0_time_s": t_v0,
            "v1_time_s": t_v1,
            "v0_headings": v0_headings_total,
            "v1_headings": v1_headings_total,
            "v0_tables": v0_tables_total,
            "v1_tables": v1_tables_total,
        },
        "pdfs": pdfs_data,
    }

    out_path = REPORTS_DIR / "ab_v1_parsing.html"
    out_path.write_text(_build_v1_html(payload), encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Axe 1 (v1) : {passed}/{len(checks)} réussies.")
    print(f"Comparateur A/B généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_v1_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — A/B Axe 1 : v0 (PyMuPDF) vs v1 (pymupdf4llm)</title>
  <style>
    :root {{
      --bg: #0f172a;
      --panel: #1e293b;
      --panel-2: #0b1220;
      --border: #334155;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    header {{
      padding: 18px 24px; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
      background: #111827;
    }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; }}
    .badge.ok {{ background: rgba(34,197,94,.15); color: var(--ok); border: 1px solid rgba(34,197,94,.4); }}
    .badge.todo {{ background: rgba(245,158,11,.15); color: var(--warn); border: 1px solid rgba(245,158,11,.4); }}
    .badge.error {{ background: rgba(239,68,68,.15); color: var(--err); border: 1px solid rgba(239,68,68,.4); }}
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 16px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px;
      padding: 14px 16px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.84rem;
      white-space: pre-wrap; overflow-x: auto;
    }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.12rem; font-weight: 700; color: var(--accent); }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .toolbar {{
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px;
    }}
    select, input[type="text"], button {{
      background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 7px 10px; font-size: 0.86rem;
    }}
    button {{ cursor: pointer; }}
    button:hover {{ border-color: var(--accent); }}
    button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    button.accent-btn {{ border-color: rgba(56,189,248,.6); color: var(--accent); }}
    label.toggle {{ display: flex; align-items: center; gap: 6px; font-size: 0.85rem; color: var(--muted); cursor: pointer; }}
    .compare {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .compare {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{
      padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033;
      display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; font-weight: 600;
    }}
    .pane-body {{ padding: 14px; max-height: 75vh; overflow: auto; background: var(--panel-2); }}
    pre.code {{
      margin: 0; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem; line-height: 1.55;
    }}
    .md-h {{ color: #38bdf8; font-weight: 700; }}
    .md-t {{ background: rgba(34,197,94,.16); color: #bbf7d0; display: inline-block; width: 100%; }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
    mark {{ background: #eab308; color: #0f172a; padding: 0 2px; border-radius: 2px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Axe 1 (v1) — Comparateur A/B : v0 (PyMuPDF brut) vs v1 (pymupdf4llm Markdown)</h1>
      <div class="sub">Compare le texte brut et le Markdown structuré page par page (titres <code>#</code> en bleu, tableaux <code>|...|</code> en vert) · Raccourcis : ← / →</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>

    <section class="card">
      <div class="kpi-grid" id="kpis"></div>
    </section>

    <section class="toolbar">
      <select id="pdf-select"></select>
      <button id="prev-btn">← Précédente</button>
      <select id="page-select"></select>
      <button id="next-btn">Suivante →</button>
      <button id="jump-q28" class="accent-btn">🎯 Voir #28 en échec (ClusterCockpit p.13)</button>
      <label class="toggle">
        <input type="checkbox" id="tables-only" />
        Pages avec tableaux Markdown uniquement
      </label>
      <input type="text" id="search-input" placeholder="Filtrer / surligner..." style="margin-left:auto; min-width:190px;" />
    </section>

    <section class="compare">
      <div class="pane">
        <div class="pane-header">
          <span>v0 — PyMuPDF brut</span>
          <span id="left-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body" id="v0-body"></div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>v1 — pymupdf4llm (Markdown)</span>
          <span id="right-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body" id="v1-body"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let currentPdfIdx = 0;
    let currentPageIdx = 0;

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function highlightSearch(htmlStr, q) {{
      if (!q) return htmlStr;
      const escapedQ = q.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
      return htmlStr.replace(new RegExp(escapedQ, "gi"), m => `<mark>${{m}}</mark>`);
    }}

    function formatMarkdownPreview(text, q) {{
      return text.split("\\n").map(line => {{
        let esc = highlightSearch(escapeHtml(line), q);
        if (/^\\s*#{1,6}\\s+/.test(line)) return `<span class="md-h">${{esc}}</span>`;
        if (/^\\s*\\|.+\\|\\s*$/.test(line)) return `<span class="md-t">${{esc}}</span>`;
        return esc;
      }}).join("\\n");
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") badge.innerHTML = '<span class="badge ok">✅ Comparaison v0 vs v1 prête</span>';
      else if (DATA.status === "todo") badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans ingest_v1.py</span>';
      else badge.innerHTML = '<span class="badge error">❌ Erreur Python</span>';

      document.getElementById("checks").innerHTML = DATA.checks.map(c => `
        <div class="card">
          <div class="check-title">${{c.ok ? "✅" : "❌"}} ${{escapeHtml(c.label)}}</div>
          <div class="check-detail">${{escapeHtml(c.detail)}}</div>
        </div>
      `).join("");

      document.getElementById("error-container").innerHTML = DATA.status !== "ok"
        ? `<div class="error-box"><strong>${{escapeHtml(DATA.error_message)}}</strong>\\n\\n${{escapeHtml(DATA.error_traceback)}}</div>`
        : "";

      const s = DATA.stats;
      document.getElementById("kpis").innerHTML = [
        ["Pages v0 → v1", `${{s.v0_pages}} → ${{s.v1_pages}}`],
        ["Titres # (v0 → v1)", `${{s.v0_headings}} → ${{s.v1_headings}}`],
        ["Tableaux MD (v0 → v1)", `${{s.v0_tables}} → ${{s.v1_tables}}`],
        ["Temps v0 vs v1", `${{s.v0_time_s}} s vs ${{s.v1_time_s}} s`],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{escapeHtml(val)}}</div><div class="lbl">${{lbl}}</div></div>`).join("");
    }}

    function populatePdfSelect() {{
      const sel = document.getElementById("pdf-select");
      sel.innerHTML = DATA.pdfs.map((p, idx) =>
        `<option value="${{idx}}">${{escapeHtml(p.name)}} (${{p.pages_count}} p. · ${{p.v1_tables}} tabl. MD)</option>`
      ).join("");
      sel.value = String(currentPdfIdx);
    }}

    function getFilteredPages(pdf) {{
      const tablesOnly = document.getElementById("tables-only").checked;
      const q = document.getElementById("search-input").value.trim().toLowerCase();
      return pdf.pages.filter(p => {{
        if (tablesOnly && p.v1_tables === 0) return false;
        if (q && !p.v0_text.toLowerCase().includes(q) && !p.v1_text.toLowerCase().includes(q)) return false;
        return true;
      }});
    }}

    function renderView() {{
      const pdf = DATA.pdfs[currentPdfIdx];
      if (!pdf) return;
      const pages = getFilteredPages(pdf);
      const pageSel = document.getElementById("page-select");

      if (!pages.length) {{
        pageSel.innerHTML = '<option>Aucune page correspondante</option>';
        document.getElementById("prev-btn").disabled = true;
        document.getElementById("next-btn").disabled = true;
        document.getElementById("v0-body").innerHTML = '<div class="empty-note">Aucune page ne correspond aux filtres.</div>';
        document.getElementById("v1-body").innerHTML = '';
        return;
      }}

      if (currentPageIdx >= pages.length) currentPageIdx = pages.length - 1;
      if (currentPageIdx < 0) currentPageIdx = 0;

      pageSel.innerHTML = pages.map((p, idx) =>
        `<option value="${{idx}}">Page ${{p.page}}${{p.v1_tables ? ` · 📊 ${{p.v1_tables}} tabl.` : ''}}</option>`
      ).join("");
      pageSel.value = String(currentPageIdx);

      const page = pages[currentPageIdx];
      const q = document.getElementById("search-input").value.trim();

      document.getElementById("prev-btn").disabled = currentPageIdx === 0;
      document.getElementById("next-btn").disabled = currentPageIdx === pages.length - 1;

      document.getElementById("left-meta").textContent = `${{pdf.name}} p.${{page.page}} · ${{page.v0_chars}} car.`;
      document.getElementById("v0-body").innerHTML = page.v0_text
        ? `<pre class="code">${{highlightSearch(escapeHtml(page.v0_text), q)}}</pre>`
        : '<div class="empty-note">Page absente en v0.</div>';

      document.getElementById("right-meta").textContent = `${{page.v1_chars}} car. · ${{page.v1_headings}} titre(s) · ${{page.v1_tables}} tableau(x)`;
      document.getElementById("v1-body").innerHTML = page.v1_text
        ? `<pre class="code">${{formatMarkdownPreview(page.v1_text, q)}}</pre>`
        : '<div class="empty-note">Implémente <code>load_pdfs_markdown()</code> dans <code>src/rag_sc26/ingest_v1.py</code> puis relance.</div>';
    }}

    document.getElementById("pdf-select").addEventListener("change", e => {{
      currentPdfIdx = Number(e.target.value);
      currentPageIdx = 0;
      renderView();
    }});
    document.getElementById("page-select").addEventListener("change", e => {{
      currentPageIdx = Number(e.target.value);
      renderView();
    }});
    document.getElementById("prev-btn").addEventListener("click", () => {{ currentPageIdx--; renderView(); }});
    document.getElementById("next-btn").addEventListener("click", () => {{ currentPageIdx++; renderView(); }});
    document.getElementById("tables-only").addEventListener("change", () => {{ currentPageIdx = 0; renderView(); }});
    document.getElementById("search-input").addEventListener("input", () => {{ currentPageIdx = 0; renderView(); }});
    document.getElementById("jump-q28").addEventListener("click", () => {{
      const idx = DATA.pdfs.findIndex(p => p.name.includes("CLUSTERCOCKPIT"));
      if (idx >= 0) {{
        currentPdfIdx = idx;
        document.getElementById("pdf-select").value = String(idx);
        document.getElementById("tables-only").checked = false;
        document.getElementById("search-input").value = "";
        const pIdx = DATA.pdfs[idx].pages.findIndex(p => p.page === 13);
        currentPageIdx = pIdx >= 0 ? pIdx : 0;
        renderView();
      }}
    }});
    document.addEventListener("keydown", e => {{
      if (document.activeElement.tagName === "INPUT") return;
      if (e.key === "ArrowLeft") {{ currentPageIdx--; renderView(); }}
      if (e.key === "ArrowRight") {{ currentPageIdx++; renderView(); }}
    }});

    renderHeader();
    populatePdfSelect();
    renderView();
  </script>
</body>
</html>
"""


_CTX_PREFIX_RE = re.compile(r"^\[Document:\s*[^|\]]+\|\s*Page:\s*\d+\s*\|\s*Section:\s*[^\]]+\]")


def _run_v2_checks(
    v1_chunks: list,
    v2_chunks: list | None,
    error: Exception | None,
) -> list[dict]:
    if error is not None or v2_chunks is None:
        return [
            {"label": "Fonction chunk_pages_contextual() implémentée", "ok": False, "detail": str(error) if error else "Aucune donnée"},
            {"label": "Identifiants chunk_id uniques", "ok": False, "detail": "En attente"},
            {"label": "Préfixe contextuel [Document | Page | Section]", "ok": False, "detail": "En attente"},
            {"label": "Aucun chunk vide", "ok": False, "detail": "En attente"},
        ]

    ids = [c.chunk_id for c in v2_chunks]
    unique_ok = len(ids) == len(set(ids)) and len(ids) > 0
    prefixed = sum(1 for c in v2_chunks if _CTX_PREFIX_RE.match(c.text.strip()))
    empty = sum(1 for c in v2_chunks if not c.text.strip())

    return [
        {
            "label": "Fonction chunk_pages_contextual() implémentée",
            "ok": len(v2_chunks) > 0,
            "detail": f"{len(v2_chunks)} chunks (vs {len(v1_chunks)} en v1)",
        },
        {
            "label": "Identifiants chunk_id uniques",
            "ok": unique_ok,
            "detail": f"{len(set(ids))}/{len(ids)} uniques",
        },
        {
            "label": "Préfixe contextuel [Document | Page | Section]",
            "ok": prefixed == len(v2_chunks) and len(v2_chunks) > 0,
            "detail": f"{prefixed}/{len(v2_chunks)} chunks préfixés",
        },
        {
            "label": "Aucun chunk vide",
            "ok": empty == 0 and len(v2_chunks) > 0,
            "detail": "OK" if empty == 0 else f"{empty} chunk(s) vide(s)",
        },
    ]


def visualize_v2_chunking(
    load_v1_fn: Callable[[Path], list[DocumentPage]],
    chunk_v1_fn: Callable,
    chunk_v2_fn: Callable,
    open_browser: bool = True,
) -> Path:
    """Compare v1 (chunking fixe 2400/360) vs v2 (Markdown + Contextual Retrieval) page par page."""
    from rag_sc26.config import V1Settings, V2Settings

    s1 = V1Settings()
    s2 = V2Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    pages = load_v1_fn(s1.pdfs_dir)
    v1_chunks = chunk_v1_fn(pages, s1.chunk_size_chars, s1.chunk_overlap_chars)

    v2_chunks = None
    error: Exception | None = None
    error_tb = ""
    try:
        v2_chunks = chunk_v2_fn(pages, s2.chunk_size_chars, s2.chunk_overlap_chars)
    except Exception as exc:
        error = exc
        error_tb = traceback.format_exc()

    checks = _run_v2_checks(v1_chunks, v2_chunks, error)

    v1_by_page: dict[tuple[str, int], list] = {}
    for c in v1_chunks:
        v1_by_page.setdefault((c.source, c.page), []).append(c)

    v2_by_page: dict[tuple[str, int], list] = {}
    for c in (v2_chunks or []):
        v2_by_page.setdefault((c.source, c.page), []).append(c)

    pages_by_pdf: dict[str, list[DocumentPage]] = {}
    for p in sorted(pages, key=lambda x: (x.source, x.page)):
        pages_by_pdf.setdefault(p.source, []).append(p)

    pdfs_data = []
    for src, pdf_pages in pages_by_pdf.items():
        pages_payload = []
        for p in pdf_pages:
            c1_list = v1_by_page.get((src, p.page), [])
            c2_list = v2_by_page.get((src, p.page), [])
            pages_payload.append(
                {
                    "page": p.page,
                    "v1_chunks": [{"id": c.chunk_id, "chars": len(c.text), "text": c.text} for c in c1_list],
                    "v2_chunks": [{"id": c.chunk_id, "chars": len(c.text), "text": c.text} for c in c2_list],
                }
            )
        pdfs_data.append(
            {
                "name": src,
                "pages_count": len(pages_payload),
                "v1_total": sum(len(x["v1_chunks"]) for x in pages_payload),
                "v2_total": sum(len(x["v2_chunks"]) for x in pages_payload),
                "pages": pages_payload,
            }
        )

    v1_lens = [len(c.text) for c in v1_chunks]
    v2_lens = [len(c.text) for c in (v2_chunks or [])]

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": {
            "v1_chunks": len(v1_chunks),
            "v2_chunks": len(v2_chunks or []),
            "v1_avg": round(sum(v1_lens) / len(v1_lens)) if v1_lens else 0,
            "v2_avg": round(sum(v2_lens) / len(v2_lens)) if v2_lens else 0,
            "v1_cfg": f"{s1.chunk_size_chars} / {s1.chunk_overlap_chars}",
            "v2_cfg": f"{s2.chunk_size_chars} / {s2.chunk_overlap_chars}",
        },
        "pdfs": pdfs_data,
    }

    out_path = REPORTS_DIR / "ab_v2_chunking.html"
    out_path.write_text(_build_v2_html(payload), encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Axe 2 (v2) : {passed}/{len(checks)} réussies.")
    print(f"Comparateur A/B généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_v2_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — A/B Axe 2 : v1 (fixe) vs v2 (Markdown + Contextual)</title>
  <style>
    :root {{
      --bg: #0f172a; --panel: #1e293b; --panel-2: #0b1220;
      --border: #334155; --text: #e2e8f0; --muted: #94a3b8;
      --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
    header {{ padding: 18px 24px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; background: #111827; }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; }}
    .badge.ok {{ background: rgba(34,197,94,.15); color: var(--ok); border: 1px solid rgba(34,197,94,.4); }}
    .badge.todo {{ background: rgba(245,158,11,.15); color: var(--warn); border: 1px solid rgba(245,158,11,.4); }}
    .badge.error {{ background: rgba(239,68,68,.15); color: var(--err); border: 1px solid rgba(239,68,68,.4); }}
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 16px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{ background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px; padding: 14px 16px; font-family: monospace; font-size: 0.84rem; white-space: pre-wrap; overflow-x: auto; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.12rem; font-weight: 700; color: var(--accent); }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px; }}
    select, button {{ background: var(--panel-2); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 7px 10px; font-size: 0.86rem; }}
    button {{ cursor: pointer; }}
    button:hover {{ border-color: var(--accent); }}
    button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    button.accent-btn {{ border-color: rgba(56,189,248,.6); color: var(--accent); }}
    .compare {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .compare {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{ padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033; display: flex; justify-content: space-between; font-size: 0.88rem; font-weight: 600; }}
    .pane-body {{ padding: 14px; max-height: 75vh; overflow: auto; background: var(--panel-2); }}
    .chunk-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 12px; overflow: hidden; }}
    .chunk-head {{ padding: 7px 11px; background: #172338; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; font-size: 0.8rem; }}
    .chunk-body {{ padding: 10px 12px; white-space: pre-wrap; word-break: break-word; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.8rem; line-height: 1.5; }}
    .ctx-line {{ display: inline-block; width: 100%; background: rgba(56,189,248,.16); color: #7dd3fc; padding: 2px 6px; border-radius: 4px; margin-bottom: 4px; font-weight: 600; }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Axe 2 (v2) — Comparateur A/B : v1 (chunking fixe) vs v2 (Markdown + Contextual Retrieval)</h1>
      <div class="sub">Compare les chunks fixes (v1) aux chunks structurés + préfixe contextuel (v2) page par page · Raccourcis : ← / →</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>
    <section class="card"><div class="kpi-grid" id="kpis"></div></section>

    <section class="toolbar">
      <select id="pdf-select"></select>
      <button id="prev-btn">← Précédente</button>
      <select id="page-select"></select>
      <button id="next-btn">Suivante →</button>
      <button id="jump-q42" class="accent-btn">🎯 Voir #42 (HPC-Workspace p.6)</button>
      <button id="jump-q28" class="accent-btn">📊 Voir #28 (ClusterCockpit p.13)</button>
    </section>

    <section class="compare">
      <div class="pane">
        <div class="pane-header"><span>v1 — Chunking fixe</span><span id="left-meta" style="color:var(--muted); font-weight:400;"></span></div>
        <div class="pane-body" id="v1-body"></div>
      </div>
      <div class="pane">
        <div class="pane-header"><span>v2 — Markdown + Contextual Retrieval</span><span id="right-meta" style="color:var(--muted); font-weight:400;"></span></div>
        <div class="pane-body" id="v2-body"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let currentPdfIdx = 0;
    let currentPageIdx = 0;

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function formatChunk(text, highlightCtx) {{
      if (!highlightCtx) return escapeHtml(text);
      const lines = text.split("\\n");
      if (lines.length && /^\\[Document:/.test(lines[0])) {{
        return `<span class="ctx-line">${{escapeHtml(lines[0])}}</span>\\n${{escapeHtml(lines.slice(1).join("\\n"))}}`;
      }}
      return escapeHtml(text);
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") badge.innerHTML = '<span class="badge ok">✅ Comparaison v1 vs v2 prête</span>';
      else if (DATA.status === "todo") badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans v2/chunking.py</span>';
      else badge.innerHTML = '<span class="badge error">❌ Erreur Python</span>';

      document.getElementById("checks").innerHTML = DATA.checks.map(c => `
        <div class="card"><div class="check-title">${{c.ok ? "✅" : "❌"}} ${{escapeHtml(c.label)}}</div><div class="check-detail">${{escapeHtml(c.detail)}}</div></div>
      `).join("");

      document.getElementById("error-container").innerHTML = DATA.status !== "ok"
        ? `<div class="error-box"><strong>${{escapeHtml(DATA.error_message)}}</strong>\\n\\n${{escapeHtml(DATA.error_traceback)}}</div>`
        : "";

      const s = DATA.stats;
      document.getElementById("kpis").innerHTML = [
        ["Chunks v1 → v2", `${{s.v1_chunks}} → ${{s.v2_chunks}}`],
        ["Taille moy. v1 → v2", `${{s.v1_avg}} → ${{s.v2_avg}} car.`],
        ["Config v1 (size/ov)", s.v1_cfg],
        ["Config v2 (size/ov)", s.v2_cfg],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{escapeHtml(val)}}</div><div class="lbl">${{lbl}}</div></div>`).join("");
    }}

    function populatePdfSelect() {{
      const sel = document.getElementById("pdf-select");
      sel.innerHTML = DATA.pdfs.map((p, idx) =>
        `<option value="${{idx}}">${{escapeHtml(p.name)}} (v1: ${{p.v1_total}} → v2: ${{p.v2_total}} chunks)</option>`
      ).join("");
      sel.value = String(currentPdfIdx);
    }}

    function renderChunks(chunks, highlightCtx) {{
      if (!chunks.length) {{
        return '<div class="empty-note">Aucun chunk (implémente <code>chunk_pages_contextual()</code> dans <code>src/rag_sc26/v2/chunking.py</code>).</div>';
      }}
      return chunks.map(c => `
        <div class="chunk-card">
          <div class="chunk-head"><code>${{escapeHtml(c.id)}}</code><span style="color:var(--muted);">${{c.chars}} car. (~${{Math.round(c.chars / 4)}} tok)</span></div>
          <div class="chunk-body">${{formatChunk(c.text, highlightCtx)}}</div>
        </div>
      `).join("");
    }}

    function renderView() {{
      const pdf = DATA.pdfs[currentPdfIdx];
      if (!pdf) return;
      const pages = pdf.pages;
      if (currentPageIdx >= pages.length) currentPageIdx = pages.length - 1;
      if (currentPageIdx < 0) currentPageIdx = 0;

      const pageSel = document.getElementById("page-select");
      pageSel.innerHTML = pages.map((p, idx) =>
        `<option value="${{idx}}">Page ${{p.page}} (v1: ${{p.v1_chunks.length}} → v2: ${{p.v2_chunks.length}})</option>`
      ).join("");
      pageSel.value = String(currentPageIdx);

      const page = pages[currentPageIdx];
      document.getElementById("prev-btn").disabled = currentPageIdx === 0;
      document.getElementById("next-btn").disabled = currentPageIdx === pages.length - 1;
      document.getElementById("left-meta").textContent = `${{page.v1_chunks.length}} chunk(s)`;
      document.getElementById("right-meta").textContent = `${{page.v2_chunks.length}} chunk(s)`;
      document.getElementById("v1-body").innerHTML = renderChunks(page.v1_chunks, false);
      document.getElementById("v2-body").innerHTML = renderChunks(page.v2_chunks, true);
    }}

    function jumpTo(namePart, pageNum) {{
      const idx = DATA.pdfs.findIndex(p => p.name.includes(namePart));
      if (idx >= 0) {{
        currentPdfIdx = idx;
        document.getElementById("pdf-select").value = String(idx);
        const pIdx = DATA.pdfs[idx].pages.findIndex(p => p.page === pageNum);
        currentPageIdx = pIdx >= 0 ? pIdx : 0;
        renderView();
      }}
    }}

    document.getElementById("pdf-select").addEventListener("change", e => {{ currentPdfIdx = Number(e.target.value); currentPageIdx = 0; renderView(); }});
    document.getElementById("page-select").addEventListener("change", e => {{ currentPageIdx = Number(e.target.value); renderView(); }});
    document.getElementById("prev-btn").addEventListener("click", () => {{ currentPageIdx--; renderView(); }});
    document.getElementById("next-btn").addEventListener("click", () => {{ currentPageIdx++; renderView(); }});
    document.getElementById("jump-q42").addEventListener("click", () => jumpTo("HPC-WORKSPACE", 6));
    document.getElementById("jump-q28").addEventListener("click", () => jumpTo("CLUSTERCOCKPIT", 13));
    document.addEventListener("keydown", e => {{
      if (e.key === "ArrowLeft") {{ currentPageIdx--; renderView(); }}
      if (e.key === "ArrowRight") {{ currentPageIdx++; renderView(); }}
    }});

    renderHeader();
    populatePdfSelect();
    renderView();
  </script>
</body>
</html>
"""


def visualize_v3_retrieval(
    dense_fn: Callable,
    hybrid_fn: Callable,
    open_browser: bool = True,
) -> Path:
    """Compare v2 (Dense seul) vs v3 (Hybride BM25 + Dense RRF) sur les 4 misses de v2 + 2 questions de contrôle."""
    from rag_sc26.config import V2Settings, V3Settings
    from rag_sc26.evaluate import load_dataset

    s2 = V2Settings()
    s3 = V3Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dataset = load_dataset(s3.golden_dataset_path)
    # 1-indexed : les 4 misses de v2 (#2, #22, #28, #42) + 2 questions de contrôle (#1, #6)
    target_indices = [2, 22, 28, 42, 1, 6]
    samples = [(i, dataset[i - 1]) for i in target_indices if 1 <= i <= len(dataset)]

    comparisons = []
    error: Exception | None = None
    error_tb = ""

    for q_idx, sample in samples:
        target_pages = set(sample.expected_pages or ([sample.page] if sample.page is not None else []))
        target_doc = sample.source_doc

        dense_res = dense_fn(sample.question, s2, top_k=s2.top_k)

        hybrid_res = []
        if error is None:
            try:
                hybrid_res = hybrid_fn(sample.question, s3, top_k=s3.top_k)
            except Exception as exc:
                error = exc
                error_tb = traceback.format_exc()

        def _fmt_res(res_list):
            hit_rank = None
            out = []
            for rnk, rc in enumerate(res_list, start=1):
                is_hit = (rc.chunk.source == target_doc) and (rc.chunk.page in target_pages)
                if is_hit and hit_rank is None:
                    hit_rank = rnk
                out.append(
                    {
                        "rank": rnk,
                        "id": rc.chunk.chunk_id,
                        "source": rc.chunk.source,
                        "page": rc.chunk.page,
                        "score": round(float(rc.score), 5),
                        "is_hit": is_hit,
                        "text": rc.chunk.text,
                    }
                )
            return hit_rank, out

        v2_hit, v2_list = _fmt_res(dense_res)
        v3_hit, v3_list = _fmt_res(hybrid_res)

        comparisons.append(
            {
                "index": q_idx,
                "category": sample.category,
                "question": sample.question,
                "target_doc": target_doc,
                "target_pages": sorted(target_pages),
                "v2_hit_rank": v2_hit,
                "v3_hit_rank": v3_hit,
                "v2_results": v2_list,
                "v3_results": v3_list,
            }
        )

    v2_hits = sum(1 for c in comparisons if c["v2_hit_rank"] is not None)
    v3_hits = sum(1 for c in comparisons if c["v3_hit_rank"] is not None)
    rescued = [c["index"] for c in comparisons if c["v2_hit_rank"] is None and c["v3_hit_rank"] is not None]

    checks = [
        {
            "label": "Fonction retrieve_hybrid() implémentée",
            "ok": error is None,
            "detail": f"{len(comparisons)} questions comparées" if error is None else str(error),
        },
        {
            "label": "Collection sc26_v2 réutilisée (0 ré-indexation)",
            "ok": s3.collection_name == "sc26_v2",
            "detail": f"collection = {s3.collection_name}",
        },
        {
            "label": "Hit@5 sur l'échantillon ciblé (v2 → v3)",
            "ok": error is None and v3_hits >= v2_hits,
            "detail": f"v2 : {v2_hits}/{len(comparisons)} → v3 : {v3_hits}/{len(comparisons)}",
        },
        {
            "label": "Questions en échec v2 repêchées par RRF",
            "ok": len(rescued) > 0,
            "detail": f"Repêchées : {', '.join(f'#{i}' for i in rescued)}" if rescued else "Aucune encore repêchée",
        },
    ]

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "comparisons": comparisons,
    }

    out_path = REPORTS_DIR / "ab_v3_retrieval.html"
    out_path.write_text(_build_v3_html(payload), encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Axe 3 (v3) : {passed}/{len(checks)} réussies.")
    print(f"Comparateur A/B généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_v3_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — A/B Axe 3 : v2 (Dense) vs v3 (Hybride BM25 + RRF)</title>
  <style>
    :root {{
      --bg: #0f172a; --panel: #1e293b; --panel-2: #0b1220;
      --border: #334155; --text: #e2e8f0; --muted: #94a3b8;
      --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
    header {{ padding: 18px 24px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; background: #111827; }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; }}
    .badge.ok {{ background: rgba(34,197,94,.15); color: var(--ok); border: 1px solid rgba(34,197,94,.4); }}
    .badge.todo {{ background: rgba(245,158,11,.15); color: var(--warn); border: 1px solid rgba(245,158,11,.4); }}
    .badge.error {{ background: rgba(239,68,68,.15); color: var(--err); border: 1px solid rgba(239,68,68,.4); }}
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 16px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{ background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px; padding: 14px 16px; font-family: monospace; font-size: 0.84rem; white-space: pre-wrap; overflow-x: auto; }}
    .q-tabs {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .q-tab {{ background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; cursor: pointer; font-size: 0.84rem; }}
    .q-tab.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    .compare {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .compare {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{ padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033; display: flex; justify-content: space-between; font-size: 0.88rem; font-weight: 600; }}
    .pane-body {{ padding: 14px; max-height: 70vh; overflow: auto; background: var(--panel-2); }}
    .res-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 10px; overflow: hidden; }}
    .res-card.hit {{ border-color: var(--ok); box-shadow: 0 0 0 1px rgba(34,197,94,.4); }}
    .res-head {{ padding: 7px 11px; background: #172338; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; font-size: 0.8rem; }}
    .res-body {{ padding: 9px 11px; white-space: pre-wrap; word-break: break-word; font-family: monospace; font-size: 0.79rem; line-height: 1.45; }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Axe 3 (v3) — Comparateur A/B : v2 (Dense seul) vs v3 (Hybride BM25 + Dense RRF)</h1>
      <div class="sub">Test ciblé sur les 4 misses de v2 (#2, #22, #28, #42) + 2 questions de contrôle (#1, #6) sur <code>sc26_v2</code></div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>
    <section class="q-tabs" id="q-tabs"></section>
    <section class="card" id="q-banner"></section>
    <section class="compare">
      <div class="pane">
        <div class="pane-header"><span>v2 — Dense seul</span><span id="v2-meta"></span></div>
        <div class="pane-body" id="v2-body"></div>
      </div>
      <div class="pane">
        <div class="pane-header"><span>v3 — Hybride BM25 + Dense (RRF)</span><span id="v3-meta"></span></div>
        <div class="pane-body" id="v3-body"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let selIdx = 0;

    function esc(s) {{ return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }}

    function renderHeader() {{
      const b = document.getElementById("status-badge");
      if (DATA.status === "ok") b.innerHTML = '<span class="badge ok">✅ Comparaison v2 vs v3 prête</span>';
      else if (DATA.status === "todo") b.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans v3/retrieve.py</span>';
      else b.innerHTML = '<span class="badge error">❌ Erreur Python</span>';

      document.getElementById("checks").innerHTML = DATA.checks.map(c => `
        <div class="card"><div class="check-title">${{c.ok ? "✅" : "❌"}} ${{esc(c.label)}}</div><div class="check-detail">${{esc(c.detail)}}</div></div>
      `).join("");

      document.getElementById("error-container").innerHTML = DATA.status !== "ok"
        ? `<div class="error-box"><strong>${{esc(DATA.error_message)}}</strong>\\n\\n${{esc(DATA.error_traceback)}}</div>`
        : "";
    }}

    function renderList(items, isV3) {{
      if (!items.length) {{
        return isV3
          ? '<div class="empty-note">Implémente <code>v3/retrieve.py</code> puis relance pour voir la fusion RRF ici.</div>'
          : '<div class="empty-note">Aucun résultat.</div>';
      }}
      return items.map(r => `
        <div class="res-card ${{r.is_hit ? 'hit' : ''}}">
          <div class="res-head">
            <span><strong>#${{r.rank}}</strong> · <code>${{esc(r.source)}}</code> (p.${{r.page}}) ${{r.is_hit ? '🎯 CIBLE' : ''}}</span>
            <span style="color:var(--accent);">score=${{r.score}}</span>
          </div>
          <div class="res-body">${{esc(r.text)}}</div>
        </div>
      `).join("");
    }}

    function renderView() {{
      document.getElementById("q-tabs").innerHTML = DATA.comparisons.map((c, idx) => {{
        const tag2 = c.v2_hit_rank ? `v2:#${{c.v2_hit_rank}}` : "v2:❌";
        const tag3 = c.v3_hit_rank ? `v3:#${{c.v3_hit_rank}}` : (DATA.status === "ok" ? "v3:❌" : "v3:…");
        return `<button class="q-tab ${{idx === selIdx ? 'active' : ''}}" data-idx="${{idx}}"><strong>#${{c.index}}</strong> (${{esc(c.category)}}) · ${{tag2}} → ${{tag3}}</button>`;
      }}).join("");

      document.querySelectorAll(".q-tab").forEach(btn => {{
        btn.addEventListener("click", () => {{ selIdx = Number(btn.dataset.idx); renderView(); }});
      }});

      const c = DATA.comparisons[selIdx];
      if (!c) return;
      document.getElementById("q-banner").innerHTML = `
        <div style="font-size:0.95rem; font-weight:600; margin-bottom:4px;">#${{c.index}} — ${{esc(c.question)}}</div>
        <div style="font-size:0.83rem; color:var(--muted);">Cible attendue : <code>${{esc(c.target_doc)}}</code> (page(s) ${{c.target_pages.join(", ")}})</div>
      `;
      document.getElementById("v2-meta").textContent = c.v2_hit_rank ? `✅ Hit #${{c.v2_hit_rank}}` : "❌ Miss";
      document.getElementById("v3-meta").textContent = c.v3_hit_rank ? `✅ Hit #${{c.v3_hit_rank}}` : (DATA.status === "ok" ? "❌ Miss" : "En attente");
      document.getElementById("v2-body").innerHTML = renderList(c.v2_results, false);
      document.getElementById("v3-body").innerHTML = renderList(c.v3_results, true);
    }}

    renderHeader();
    renderView();
  </script>
</body>
</html>
"""


def visualize_v4_rerank(
    dense_fn: Callable,
    rerank_fn: Callable,
    open_browser: bool = True,
) -> Path:
    """Compare v2 (Dense top-5) vs v4a (FlashRank ONNX) vs v4b (Gemini Listwise) sur 6 questions ciblées."""
    from rag_sc26.config import V2Settings, V4aSettings, V4bSettings
    from rag_sc26.evaluate import load_dataset

    s2 = V2Settings()
    s4a = V4aSettings()
    s4b = V4bSettings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dataset = load_dataset(s2.golden_dataset_path)
    target_indices = [2, 22, 28, 42, 1, 6]
    samples = [(i, dataset[i - 1]) for i in target_indices if 1 <= i <= len(dataset)]

    comparisons = []
    err_4a: Exception | None = None
    err_4b: Exception | None = None
    tb_4a = tb_4b = ""

    for q_idx, sample in samples:
        target_pages = set(sample.expected_pages or ([sample.page] if sample.page is not None else []))
        target_doc = sample.source_doc

        res_v2 = dense_fn(sample.question, s2, top_k=s2.top_k)

        res_4a = []
        if err_4a is None:
            try:
                res_4a = rerank_fn(sample.question, s4a, top_k=s4a.top_k)
            except Exception as exc:
                err_4a = exc
                tb_4a = traceback.format_exc()

        res_4b = []
        if err_4b is None:
            try:
                res_4b = rerank_fn(sample.question, s4b, top_k=s4b.top_k)
            except Exception as exc:
                err_4b = exc
                tb_4b = traceback.format_exc()

        def _fmt(res_list):
            hit_rank = None
            out = []
            for rnk, rc in enumerate(res_list, start=1):
                is_hit = (rc.chunk.source == target_doc) and (rc.chunk.page in target_pages)
                if is_hit and hit_rank is None:
                    hit_rank = rnk
                out.append(
                    {
                        "rank": rnk,
                        "source": rc.chunk.source,
                        "page": rc.chunk.page,
                        "score": round(float(rc.score), 4),
                        "is_hit": is_hit,
                        "text": rc.chunk.text[:450],
                    }
                )
            return hit_rank, out

        h2, l2 = _fmt(res_v2)
        h4a, l4a = _fmt(res_4a)
        h4b, l4b = _fmt(res_4b)

        comparisons.append(
            {
                "index": q_idx,
                "category": sample.category,
                "question": sample.question,
                "target_doc": target_doc,
                "target_pages": sorted(target_pages),
                "v2_hit": h2,
                "v4a_hit": h4a,
                "v4b_hit": h4b,
                "v2_results": l2,
                "v4a_results": l4a,
                "v4b_results": l4b,
            }
        )

    c_v2 = sum(1 for c in comparisons if c["v2_hit"] is not None)
    c_4a = sum(1 for c in comparisons if c["v4a_hit"] is not None)
    c_4b = sum(1 for c in comparisons if c["v4b_hit"] is not None)

    checks = [
        {"label": "v4a — FlashRank ONNX (CPU local)", "ok": err_4a is None, "detail": f"Hit@5 : {c_4a}/{len(comparisons)}" if err_4a is None else str(err_4a)},
        {"label": "v4b — Gemini Listwise Reranker", "ok": err_4b is None, "detail": f"Hit@5 : {c_4b}/{len(comparisons)}" if err_4b is None else str(err_4b)},
        {"label": "Comparaison vs v2 (Dense seul)", "ok": (c_4a > c_v2) or (c_4b > c_v2), "detail": f"v2: {c_v2}/6 · v4a: {c_4a}/6 · v4b: {c_4b}/6"},
    ]

    payload = {
        "checks": checks,
        "err_4a": tb_4a,
        "err_4b": tb_4b,
        "comparisons": comparisons,
    }

    out_path = REPORTS_DIR / "ab_v4_rerank.html"
    out_path.write_text(_build_v4_html(payload), encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Axe 4 (v4a & v4b) : {passed}/{len(checks)} réussies.")
    print(f"Comparateur A/B généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_v4_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — A/B Axe 4 : v2 vs v4a (FlashRank) vs v4b (Gemini)</title>
  <style>
    :root {{
      --bg: #0f172a; --panel: #1e293b; --panel-2: #0b1220;
      --border: #334155; --text: #e2e8f0; --muted: #94a3b8;
      --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
    header {{ padding: 18px 24px; border-bottom: 1px solid var(--border); background: #111827; }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    main {{ padding: 20px 24px; max-width: 1700px; margin: 0 auto; display: grid; gap: 16px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .q-tabs {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .q-tab {{ background: var(--panel); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; cursor: pointer; font-size: 0.83rem; }}
    .q-tab.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    .compare3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; align-items: start; }}
    @media (max-width: 1100px) {{ .compare3 {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{ padding: 10px 12px; border-bottom: 1px solid var(--border); background: #162033; display: flex; justify-content: space-between; font-size: 0.85rem; font-weight: 600; }}
    .pane-body {{ padding: 12px; max-height: 70vh; overflow: auto; background: var(--panel-2); }}
    .res-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 10px; overflow: hidden; }}
    .res-card.hit {{ border-color: var(--ok); box-shadow: 0 0 0 1px rgba(34,197,94,.4); }}
    .res-head {{ padding: 6px 10px; background: #172338; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; font-size: 0.78rem; }}
    .res-body {{ padding: 8px 10px; white-space: pre-wrap; word-break: break-word; font-family: monospace; font-size: 0.76rem; line-height: 1.4; }}
    .empty-note {{ color: var(--warn); font-size: 0.86rem; padding: 12px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <h1>Axe 4 — Comparateur 3 colonnes : v2 (Dense) vs v4a (FlashRank ONNX) vs v4b (Gemini Rerank)</h1>
    <div class="sub">Test ciblé sur les 4 misses de v2 (#2, #22, #28, #42) + 2 contrôles (#1, #6) sur <code>sc26_v2</code></div>
  </header>
  <main>
    <section class="grid-checks" id="checks"></section>
    <section class="q-tabs" id="q-tabs"></section>
    <section class="card" id="q-banner"></section>
    <section class="compare3">
      <div class="pane"><div class="pane-header"><span>v2 — Dense seul</span><span id="m-v2"></span></div><div class="pane-body" id="b-v2"></div></div>
      <div class="pane"><div class="pane-header"><span>v4a — FlashRank ONNX (CPU)</span><span id="m-4a"></span></div><div class="pane-body" id="b-4a"></div></div>
      <div class="pane"><div class="pane-header"><span>v4b — Gemini Reranker</span><span id="m-4b"></span></div><div class="pane-body" id="b-4b"></div></div>
    </section>
  </main>
  <script>
    const DATA = {data_json};
    let sel = 0;
    const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
    document.getElementById("checks").innerHTML = DATA.checks.map(c => `<div class="card"><div class="check-title">${{c.ok ? "✅" : "❌"}} ${{esc(c.label)}}</div><div class="check-detail">${{esc(c.detail)}}</div></div>`).join("");
    function renderCol(items, placeholder) {{
      if (!items.length) return `<div class="empty-note">${{placeholder}}</div>`;
      return items.map(r => `<div class="res-card ${{r.is_hit ? 'hit' : ''}}"><div class="res-head"><span><strong>#${{r.rank}}</strong> · <code>${{esc(r.source)}}</code> p.${{r.page}} ${{r.is_hit ? '🎯' : ''}}</span><span>${{r.score}}</span></div><div class="res-body">${{esc(r.text)}}</div></div>`).join("");
    }}
    function render() {{
      document.getElementById("q-tabs").innerHTML = DATA.comparisons.map((c, i) => {{
        const f = h => h ? `#${{h}}` : "❌";
        return `<button class="q-tab ${{i === sel ? 'active' : ''}}" data-i="${{i}}"><strong>#${{c.index}}</strong> · v2:${{f(c.v2_hit)}} | 4a:${{f(c.v4a_hit)}} | 4b:${{f(c.v4b_hit)}}</button>`;
      }}).join("");
      document.querySelectorAll(".q-tab").forEach(b => b.addEventListener("click", () => {{ sel = Number(b.dataset.i); render(); }}));
      const c = DATA.comparisons[sel];
      if (!c) return;
      document.getElementById("q-banner").innerHTML = `<div style="font-weight:600;">#${{c.index}} (${{esc(c.category)}}) — ${{esc(c.question)}}</div><div style="font-size:0.83rem; color:var(--muted);">Cible : <code>${{esc(c.target_doc)}}</code> p. ${{c.target_pages.join(", ")}}</div>`;
      document.getElementById("m-v2").textContent = c.v2_hit ? `✅ #${{c.v2_hit}}` : "❌ Miss";
      document.getElementById("m-4a").textContent = c.v4a_hit ? `✅ #${{c.v4a_hit}}` : "❌ Miss";
      document.getElementById("m-4b").textContent = c.v4b_hit ? `✅ #${{c.v4b_hit}}` : "❌ Miss";
      document.getElementById("b-v2").innerHTML = renderCol(c.v2_results, "Aucun résultat");
      document.getElementById("b-4a").innerHTML = renderCol(c.v4a_results, "Code rerank_flashrank() dans v4/rerank.py");
      document.getElementById("b-4b").innerHTML = renderCol(c.v4b_results, "Code rerank_gemini() dans v4/rerank.py");
    }}
    render();
  </script>
</body>
</html>
"""
