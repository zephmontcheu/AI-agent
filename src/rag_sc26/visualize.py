"""Visualiseur HTML interactif pour suivre et inspecter chaque étape du RAG.

Génère un rapport HTML autonome dans `reports/` et l'ouvre automatiquement
dans le navigateur (compatible WSL2 Windows + Linux/macOS).
"""

from __future__ import annotations

import json
import subprocess
import traceback
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pymupdf

from rag_sc26.config import ROOT_DIR, Settings
from rag_sc26.v0.ingest import detect_printed_page_offset
from rag_sc26.models import Chunk, DocumentPage, GenerationTrace, RetrievedChunk

REPORTS_DIR = ROOT_DIR / "reports"


def open_in_browser(html_path: Path) -> None:
    """Ouvre un fichier HTML dans le navigateur par défaut (gère WSL2)."""
    resolved = html_path.resolve()
    try:
        proc_version = Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
    except OSError:
        proc_version = ""

    if "microsoft" in proc_version:
        try:
            win_path = subprocess.check_output(
                ["wslpath", "-w", str(resolved)], text=True
            ).strip()
            subprocess.Popen(
                ["explorer.exe", win_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass

    webbrowser.open(resolved.as_uri())


def _render_pdf_pages_cached(pdfs_dir: Path, assets_dir: Path, dpi: int = 110) -> dict[str, list[dict]]:
    """Rend les pages PDF en PNG (avec cache sur disque) et renvoie leurs métadonnées."""
    pdf_files = sorted(pdfs_dir.glob("*.pdf"))
    catalog: dict[str, list[dict]] = {}

    for pdf_path in pdf_files:
        stem = pdf_path.stem
        out_dir = assets_dir / stem
        out_dir.mkdir(parents=True, exist_ok=True)

        doc = pymupdf.open(pdf_path)
        offset = detect_printed_page_offset(doc)
        pages_meta: list[dict] = []
        for idx, page in enumerate(doc, start=1):
            img_name = f"p{idx:03d}.png"
            img_path = out_dir / img_name
            if not img_path.exists():
                pix = page.get_pixmap(dpi=dpi)
                pix.save(img_path)
            pages_meta.append(
                {
                    "page": idx + offset,
                    "img": f"pages/{stem}/{img_name}",
                }
            )
        doc.close()
        catalog[pdf_path.name] = pages_meta

    return catalog


def _run_step1_checks(
    pages: list[DocumentPage] | None,
    pdf_catalog: dict[str, list[dict]],
    error: Exception | None,
) -> list[dict]:
    """Exécute des vérifications pédagogiques sur la sortie de `load_pdfs`."""
    if error is not None or pages is None:
        return [
            {
                "label": "Fonction load_pdfs() implémentée",
                "ok": False,
                "detail": str(error) if error else "Aucune donnée retournée",
            },
            {"label": "Tous les PDF du dossier chargés", "ok": False, "detail": "En attente"},
            {"label": "Pages vides filtrées", "ok": False, "detail": "En attente"},
            {"label": "Numérotation des pages 1-indexée", "ok": False, "detail": "En attente"},
        ]

    expected_sources = set(pdf_catalog.keys())
    found_sources = {p.source for p in pages}
    empty_pages = [p for p in pages if not p.text.strip()]
    bad_page_nums = [p for p in pages if p.page < 0]

    return [
        {
            "label": "Fonction load_pdfs() implémentée",
            "ok": True,
            "detail": f"{len(pages)} pages extraites sans erreur",
        },
        {
            "label": "Tous les PDF du dossier chargés",
            "ok": expected_sources.issubset(found_sources) and len(expected_sources) > 0,
            "detail": f"{len(found_sources)}/{len(expected_sources)} PDF présents",
        },
        {
            "label": "Pages vides filtrées",
            "ok": len(empty_pages) == 0,
            "detail": "Aucune page vide" if not empty_pages else f"{len(empty_pages)} page(s) vide(s) détectée(s)",
        },
        {
            "label": "Numérotation des pages imprimées",
            "ok": len(bad_page_nums) == 0 and len(pages) > 0,
            "detail": "OK (pages >= 0, 0 réservée aux couvertures non numérotées)" if not bad_page_nums else f"{len(bad_page_nums)} page(s) avec numéro < 0",
        },
    ]


def visualize_step1(
    load_pdfs_fn: Callable[[Path], list[DocumentPage]],
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Exécute `load_pdfs`, génère un rapport HTML interactif et l'ouvre dans le navigateur."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    assets_dir = REPORTS_DIR / "pages"

    print(f"Préparation des aperçus PDF depuis {settings.pdfs_dir} (avec cache)...")
    pdf_catalog = _render_pdf_pages_cached(settings.pdfs_dir, assets_dir)

    pages: list[DocumentPage] | None = None
    error: Exception | None = None
    error_tb = ""

    try:
        pages = load_pdfs_fn(settings.pdfs_dir)
    except Exception as exc:
        error = exc
        error_tb = traceback.format_exc()

    checks = _run_step1_checks(pages, pdf_catalog, error)

    # Indexe le texte extrait par (source, page)
    extracted_map: dict[tuple[str, int], str] = {}
    if pages:
        for p in pages:
            extracted_map[(p.source, p.page)] = p.text

    # Construit les données JSON embarquées pour le navigateur
    pdfs_data = []
    for pdf_name, page_list in pdf_catalog.items():
        enriched_pages = []
        extracted_count = 0
        short_count = 0
        total_chars = 0
        for item in page_list:
            pnum = item["page"]
            text = extracted_map.get((pdf_name, pnum))
            chars = len(text) if text is not None else 0
            lines = len(text.splitlines()) if text else 0
            if text is not None:
                extracted_count += 1
                total_chars += chars
                if chars < 100:
                    short_count += 1
            enriched_pages.append(
                {
                    "page": pnum,
                    "img": item["img"],
                    "extracted": text is not None,
                    "text": text or "",
                    "chars": chars,
                    "lines": lines,
                    "suspect": (text is None) or (chars < 100),
                }
            )
        pdfs_data.append(
            {
                "name": pdf_name,
                "total_pages": len(page_list),
                "extracted_pages": extracted_count,
                "skipped_pages": len(page_list) - extracted_count,
                "short_pages": short_count,
                "avg_chars": round(total_chars / extracted_count) if extracted_count else 0,
                "pages": enriched_pages,
            }
        )

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "pdfs": pdfs_data,
    }

    html_content = _build_step1_html(payload)
    out_path = REPORTS_DIR / "step1_ingest.html"
    out_path.write_text(html_content, encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Étape 1 : {passed}/{len(checks)} réussies.")
    print(f"Rapport interactif généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_step1_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Étape 1 : Inspection Ingestion PDF</title>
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
      padding: 18px 24px;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      background: #111827;
    }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    .badge {{
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.82rem;
      font-weight: 600;
    }}
    .badge.ok {{ background: rgba(34,197,94,.15); color: var(--ok); border: 1px solid rgba(34,197,94,.4); }}
    .badge.todo {{ background: rgba(245,158,11,.15); color: var(--warn); border: 1px solid rgba(245,158,11,.4); }}
    .badge.error {{ background: rgba(239,68,68,.15); color: var(--err); border: 1px solid rgba(239,68,68,.4); }}
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 18px; }}
    .grid-checks {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 12px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .check-title {{ font-weight: 600; font-size: 0.92rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.84rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1);
      border: 1px solid rgba(239,68,68,.4);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.85rem;
      white-space: pre-wrap;
      overflow-x: auto;
    }}
    .stats-row {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 12px;
    }}
    .pdf-card {{ cursor: pointer; transition: border-color .15s; }}
    .pdf-card.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    .pdf-card h3 {{ margin: 0 0 8px 0; font-size: 0.95rem; word-break: break-word; }}
    .metrics {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 0.82rem; color: var(--muted); }}
    .metrics strong {{ color: var(--text); }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 16px;
    }}
    select, input[type="text"], button {{
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 7px 10px;
      font-size: 0.88rem;
    }}
    button {{ cursor: pointer; }}
    button:hover {{ border-color: var(--accent); }}
    button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    label.toggle {{ display: flex; align-items: center; gap: 6px; font-size: 0.86rem; color: var(--muted); cursor: pointer; }}
    .compare {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      align-items: start;
    }}
    @media (max-width: 960px) {{
      .compare {{ grid-template-columns: 1fr; }}
    }}
    .pane {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
    }}
    .pane-header {{
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
      background: #162033;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.88rem;
      font-weight: 600;
    }}
    .pane-body {{
      padding: 14px;
      max-height: 75vh;
      overflow: auto;
      background: var(--panel-2);
    }}
    .pane-body img {{
      width: 100%;
      height: auto;
      border-radius: 6px;
      background: #fff;
      display: block;
    }}
    pre.extracted {{
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.84rem;
      line-height: 1.55;
      color: #f1f5f9;
    }}
    .empty-note {{
      color: var(--warn);
      font-size: 0.9rem;
      padding: 12px;
      border: 1px dashed rgba(245,158,11,.5);
      border-radius: 8px;
    }}
    mark {{ background: #eab308; color: #0f172a; padding: 0 2px; border-radius: 2px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Étape 1 — Inspection de l'ingestion PDF (PyMuPDF)</h1>
      <div class="sub">Compare chaque page PDF originale avec le texte extrait par ton code <code>load_pdfs()</code> · Raccourcis : ← / →</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>
    <section class="stats-row" id="pdf-cards"></section>

    <section class="toolbar">
      <select id="pdf-select"></select>
      <button id="prev-btn">← Précédente</button>
      <select id="page-select"></select>
      <button id="next-btn">Suivante →</button>
      <label class="toggle">
        <input type="checkbox" id="suspect-only" />
        Pages suspectes / vides uniquement (&lt; 100 car.)
      </label>
      <input type="text" id="search-input" placeholder="Filtrer / surligner un mot..." style="margin-left:auto; min-width:220px;" />
    </section>

    <section class="compare">
      <div class="pane">
        <div class="pane-header">
          <span>Page PDF originale</span>
          <span id="left-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body">
          <img id="page-img" alt="Aperçu PDF" />
        </div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>Texte extrait par load_pdfs()</span>
          <span id="right-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body" id="text-container"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let currentPdfIdx = 0;
    let currentPageIdx = 0;

    function escapeHtml(str) {{
      return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") {{
        badge.innerHTML = '<span class="badge ok">✅ Extraction exécutée</span>';
      }} else if (DATA.status === "todo") {{
        badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans ingest.py</span>';
      }} else {{
        badge.innerHTML = '<span class="badge error">❌ Erreur Python</span>';
      }}

      const checksEl = document.getElementById("checks");
      checksEl.innerHTML = DATA.checks.map(c => `
        <div class="card">
          <div class="check-title">${{c.ok ? "✅" : "❌"}} ${{escapeHtml(c.label)}}</div>
          <div class="check-detail">${{escapeHtml(c.detail)}}</div>
        </div>
      `).join("");

      const errEl = document.getElementById("error-container");
      if (DATA.status !== "ok") {{
        errEl.innerHTML = `<div class="error-box"><strong>${{escapeHtml(DATA.error_message)}}</strong>\\n\\n${{escapeHtml(DATA.error_traceback)}}</div>`;
      }} else {{
        errEl.innerHTML = "";
      }}
    }}

    function getFilteredPages(pdf) {{
      const suspectOnly = document.getElementById("suspect-only").checked;
      const q = document.getElementById("search-input").value.trim().toLowerCase();
      return pdf.pages.filter(p => {{
        if (suspectOnly && !p.suspect) return false;
        if (q && !p.text.toLowerCase().includes(q)) return false;
        return true;
      }});
    }}

    function renderPdfCards() {{
      const container = document.getElementById("pdf-cards");
      container.innerHTML = DATA.pdfs.map((pdf, idx) => `
        <div class="card pdf-card ${{idx === currentPdfIdx ? 'active' : ''}}" data-idx="${{idx}}">
          <h3>📄 ${{escapeHtml(pdf.name)}}</h3>
          <div class="metrics">
            <span>Pages : <strong>${{pdf.total_pages}}</strong></span>
            <span>Extraites : <strong>${{pdf.extracted_pages}}</strong></span>
            <span>Ignorées : <strong>${{pdf.skipped_pages}}</strong></span>
            <span>Courtes (&lt;100) : <strong>${{pdf.short_pages}}</strong></span>
            <span>Moy. : <strong>${{pdf.avg_chars}} car./p</strong></span>
          </div>
        </div>
      `).join("");

      container.querySelectorAll(".pdf-card").forEach(el => {{
        el.addEventListener("click", () => {{
          currentPdfIdx = Number(el.dataset.idx);
          currentPageIdx = 0;
          document.getElementById("pdf-select").value = String(currentPdfIdx);
          renderPdfCards();
          renderPageView();
        }});
      }});
    }}

    function populatePdfSelect() {{
      const sel = document.getElementById("pdf-select");
      sel.innerHTML = DATA.pdfs.map((p, idx) => `<option value="${{idx}}">${{escapeHtml(p.name)}} (${{p.total_pages}} p.)</option>`).join("");
      sel.value = String(currentPdfIdx);
    }}

    function renderPageView() {{
      const pdf = DATA.pdfs[currentPdfIdx];
      if (!pdf) return;
      const pages = getFilteredPages(pdf);
      const pageSel = document.getElementById("page-select");

      if (pages.length === 0) {{
        pageSel.innerHTML = '<option>Aucune page correspondante</option>';
        document.getElementById("prev-btn").disabled = true;
        document.getElementById("next-btn").disabled = true;
        document.getElementById("page-img").src = "";
        document.getElementById("left-meta").textContent = "";
        document.getElementById("right-meta").textContent = "";
        document.getElementById("text-container").innerHTML = '<div class="empty-note">Aucune page ne correspond aux filtres actuels.</div>';
        return;
      }}

      if (currentPageIdx >= pages.length) currentPageIdx = pages.length - 1;
      if (currentPageIdx < 0) currentPageIdx = 0;

      pageSel.innerHTML = pages.map((p, idx) => {{
        const flag = !p.extracted ? " (non extraite)" : (p.chars < 100 ? " ⚠️ courte" : "");
        return `<option value="${{idx}}">Page ${{p.page}}${{flag}}</option>`;
      }}).join("");
      pageSel.value = String(currentPageIdx);

      const page = pages[currentPageIdx];
      document.getElementById("prev-btn").disabled = currentPageIdx === 0;
      document.getElementById("next-btn").disabled = currentPageIdx === pages.length - 1;

      document.getElementById("page-img").src = page.img;
      document.getElementById("left-meta").textContent = `${{pdf.name}} — Page ${{page.page}} / ${{pdf.total_pages}}`;

      const textContainer = document.getElementById("text-container");
      if (!page.extracted) {{
        document.getElementById("right-meta").textContent = "Non extraite";
        textContainer.innerHTML = '<div class="empty-note">Cette page n\\'a pas été retournée par <code>load_pdfs()</code> (soit la fonction n\\'est pas encore codée, soit la page était vide et a été ignorée).</div>';
      }} else {{
        document.getElementById("right-meta").textContent = `${{page.chars}} caractères · ${{page.lines}} lignes${{page.chars < 100 ? ' · ⚠️ page très courte' : ''}}`;
        let htmlText = escapeHtml(page.text);
        const q = document.getElementById("search-input").value.trim();
        if (q) {{
          const escapedQ = q.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
          htmlText = htmlText.replace(new RegExp(escapedQ, "gi"), m => `<mark>${{m}}</mark>`);
        }}
        textContainer.innerHTML = `<pre class="extracted">${{htmlText}}</pre>`;
      }}
    }}

    document.getElementById("pdf-select").addEventListener("change", e => {{
      currentPdfIdx = Number(e.target.value);
      currentPageIdx = 0;
      renderPdfCards();
      renderPageView();
    }});
    document.getElementById("page-select").addEventListener("change", e => {{
      currentPageIdx = Number(e.target.value);
      renderPageView();
    }});
    document.getElementById("prev-btn").addEventListener("click", () => {{
      currentPageIdx--;
      renderPageView();
    }});
    document.getElementById("next-btn").addEventListener("click", () => {{
      currentPageIdx++;
      renderPageView();
    }});
    document.getElementById("suspect-only").addEventListener("change", () => {{
      currentPageIdx = 0;
      renderPageView();
    }});
    document.getElementById("search-input").addEventListener("input", () => {{
      currentPageIdx = 0;
      renderPageView();
    }});
    document.addEventListener("keydown", e => {{
      if (document.activeElement.tagName === "INPUT") return;
      if (e.key === "ArrowLeft") {{ currentPageIdx--; renderPageView(); }}
      if (e.key === "ArrowRight") {{ currentPageIdx++; renderPageView(); }}
    }});

    renderHeader();
    populatePdfSelect();
    renderPdfCards();
    renderPageView();
  </script>
</body>
</html>
"""


def _compute_overlap_len(prev_text: str, next_text: str, max_check: int) -> int:
    """Trouve la longueur du recouvrement entre la fin de `prev_text` et le début de `next_text`."""
    limit = min(len(prev_text), len(next_text), max_check + 64)
    for k in range(limit, 15, -1):
        if prev_text.endswith(next_text[:k]):
            return k
    return 0


def _run_step2_checks(
    chunks: list[Chunk] | None,
    chunk_size: int,
    overlap: int,
    error: Exception | None,
) -> list[dict]:
    """Vérifications pédagogiques sur la sortie de `chunk_pages`."""
    if error is not None or chunks is None:
        return [
            {
                "label": "Fonction chunk_pages() implémentée",
                "ok": False,
                "detail": str(error) if error else "Aucune donnée retournée",
            },
            {"label": "Identifiants chunk_id uniques", "ok": False, "detail": "En attente"},
            {"label": f"Taille max respectée (<= {chunk_size} car.)", "ok": False, "detail": "En attente"},
            {"label": "Overlap détecté sur les pages multi-chunks", "ok": False, "detail": "En attente"},
        ]

    ids = [c.chunk_id for c in chunks]
    unique_ok = len(ids) == len(set(ids)) and len(ids) > 0
    oversized = [c for c in chunks if len(c.text) > chunk_size]
    empty_chunks = [c for c in chunks if not c.text.strip()]

    # Vérifie l'overlap entre chunks consécutifs d'une même page
    by_page: dict[tuple[str, int], list[Chunk]] = {}
    for c in chunks:
        by_page.setdefault((c.source, c.page), []).append(c)

    multi_pairs = 0
    overlap_hits = 0
    for page_chunks in by_page.values():
        if len(page_chunks) > 1:
            ordered = sorted(page_chunks, key=lambda x: x.chunk_index)
            for a, b in zip(ordered, ordered[1:]):
                multi_pairs += 1
                if overlap == 0 or _compute_overlap_len(a.text, b.text, overlap) > 0:
                    overlap_hits += 1

    overlap_ok = (multi_pairs == 0 and len(chunks) > 0) or (multi_pairs > 0 and overlap_hits == multi_pairs)

    return [
        {
            "label": "Fonction chunk_pages() implémentée",
            "ok": len(chunks) > 0 and len(empty_chunks) == 0,
            "detail": f"{len(chunks)} chunks générés" + (f" ({len(empty_chunks)} vides)" if empty_chunks else ""),
        },
        {
            "label": "Identifiants chunk_id uniques",
            "ok": unique_ok,
            "detail": f"{len(set(ids))}/{len(ids)} identifiants uniques",
        },
        {
            "label": f"Taille max respectée (<= {chunk_size} car.)",
            "ok": len(oversized) == 0 and len(chunks) > 0,
            "detail": "Tous dans la limite" if not oversized else f"{len(oversized)} chunk(s) dépassent {chunk_size} car.",
        },
        {
            "label": "Overlap détecté sur les pages multi-chunks",
            "ok": overlap_ok,
            "detail": (
                "Aucune page > 1 chunk (essaie un chunk_size plus petit)"
                if multi_pairs == 0
                else f"{overlap_hits}/{multi_pairs} transitions avec recouvrement"
            ),
        },
    ]


def visualize_step2(
    load_pdfs_fn: Callable[[Path], list[DocumentPage]],
    chunk_pages_fn: Callable[[list[DocumentPage], int, int], list[Chunk]],
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Exécute `load_pdfs` + `chunk_pages`, génère un rapport HTML interactif et l'ouvre."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    pages: list[DocumentPage] = []
    chunks: list[Chunk] | None = None
    error: Exception | None = None
    error_tb = ""

    try:
        pages = load_pdfs_fn(settings.pdfs_dir)
        chunks = chunk_pages_fn(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
    except Exception as exc:
        error = exc
        error_tb = traceback.format_exc()

    checks = _run_step2_checks(chunks, settings.chunk_size_chars, settings.chunk_overlap_chars, error)

    # Regroupe les pages par PDF et associe les chunks + longueurs d'overlap
    chunks_by_page: dict[tuple[str, int], list[Chunk]] = {}
    if chunks:
        for c in chunks:
            chunks_by_page.setdefault((c.source, c.page), []).append(c)

    pages_by_pdf: dict[str, list[DocumentPage]] = {}
    for p in sorted(pages, key=lambda x: (x.source, x.page)):
        pages_by_pdf.setdefault(p.source, []).append(p)

    # Histogramme de distribution des tailles (6 tranches)
    chunk_lengths = [len(c.text) for c in (chunks or [])]
    step_bin = max(1, settings.chunk_size_chars // 6)
    bins = []
    for i in range(6):
        lo = i * step_bin
        hi = (i + 1) * step_bin if i < 5 else max(settings.chunk_size_chars, max(chunk_lengths, default=0))
        cnt = sum(1 for length in chunk_lengths if (lo <= length <= hi if i == 5 else lo <= length < hi))
        bins.append({"label": f"{lo}-{hi}", "count": cnt})

    pdfs_data = []
    for pdf_name, pdf_pages in pages_by_pdf.items():
        pdf_chunks_total = 0
        multi_chunk_pages = 0
        pages_payload = []

        for p in pdf_pages:
            p_chunks = sorted(chunks_by_page.get((pdf_name, p.page), []), key=lambda x: x.chunk_index)
            pdf_chunks_total += len(p_chunks)
            if len(p_chunks) > 1:
                multi_chunk_pages += 1

            chunk_items = []
            for idx, ch in enumerate(p_chunks):
                prev_ov = (
                    _compute_overlap_len(p_chunks[idx - 1].text, ch.text, settings.chunk_overlap_chars)
                    if idx > 0
                    else 0
                )
                next_ov = (
                    _compute_overlap_len(ch.text, p_chunks[idx + 1].text, settings.chunk_overlap_chars)
                    if idx + 1 < len(p_chunks)
                    else 0
                )
                chunk_items.append(
                    {
                        "chunk_id": ch.chunk_id,
                        "chunk_index": ch.chunk_index,
                        "text": ch.text,
                        "chars": len(ch.text),
                        "approx_tokens": round(len(ch.text) / 4),
                        "prev_overlap": prev_ov,
                        "next_overlap": next_ov,
                    }
                )

            pages_payload.append(
                {
                    "page": p.page,
                    "text": p.text,
                    "chars": len(p.text),
                    "chunk_count": len(chunk_items),
                    "chunks": chunk_items,
                }
            )

        pdfs_data.append(
            {
                "name": pdf_name,
                "pages_count": len(pdf_pages),
                "chunks_count": pdf_chunks_total,
                "multi_chunk_pages": multi_chunk_pages,
                "pages": pages_payload,
            }
        )

    global_stats = {
        "total_pages": len(pages),
        "total_chunks": len(chunks or []),
        "min_chars": min(chunk_lengths, default=0),
        "avg_chars": round(sum(chunk_lengths) / len(chunk_lengths)) if chunk_lengths else 0,
        "max_chars": max(chunk_lengths, default=0),
        "chunk_size_chars": settings.chunk_size_chars,
        "chunk_overlap_chars": settings.chunk_overlap_chars,
    }

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": global_stats,
        "histogram": bins,
        "pdfs": pdfs_data,
    }

    html_content = _build_step2_html(payload)
    out_path = REPORTS_DIR / "step2_chunking.html"
    out_path.write_text(html_content, encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Étape 2 : {passed}/{len(checks)} réussies.")
    print(f"Rapport interactif généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_step2_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Étape 2 : Inspection Chunking & Overlap</title>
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
      padding: 18px 24px;
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      background: #111827;
    }}
    header h1 {{ margin: 0; font-size: 1.2rem; }}
    header .sub {{ color: var(--muted); font-size: 0.9rem; }}
    .badge {{ padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; font-weight: 600; }}
    .badge.ok {{ background: rgba(34,197,94,.15); color: var(--ok); border: 1px solid rgba(34,197,94,.4); }}
    .badge.todo {{ background: rgba(245,158,11,.15); color: var(--warn); border: 1px solid rgba(245,158,11,.4); }}
    .badge.error {{ background: rgba(239,68,68,.15); color: var(--err); border: 1px solid rgba(239,68,68,.4); }}
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 18px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.92rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.84rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1);
      border: 1px solid rgba(239,68,68,.4);
      border-radius: 10px;
      padding: 14px 16px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.85rem;
      white-space: pre-wrap;
      overflow-x: auto;
    }}
    .overview-grid {{ display: grid; grid-template-columns: 1fr 1.2fr; gap: 14px; }}
    @media (max-width: 960px) {{ .overview-grid {{ grid-template-columns: 1fr; }} }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.2rem; font-weight: 700; color: var(--accent); }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .hist {{ display: flex; align-items: flex-end; gap: 10px; height: 110px; padding-top: 10px; }}
    .hist-col {{ flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; justify-content: flex-end; }}
    .hist-bar {{ width: 100%; background: linear-gradient(180deg, #38bdf8, #0284c7); border-radius: 4px 4px 0 0; min-height: 2px; }}
    .hist-cnt {{ font-size: 0.75rem; color: var(--text); }}
    .hist-lbl {{ font-size: 0.72rem; color: var(--muted); text-align: center; }}
    .toolbar {{
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px;
    }}
    select, input[type="text"], button {{
      background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 7px 10px; font-size: 0.88rem;
    }}
    button {{ cursor: pointer; }}
    button:hover {{ border-color: var(--accent); }}
    button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
    label.toggle {{ display: flex; align-items: center; gap: 6px; font-size: 0.86rem; color: var(--muted); cursor: pointer; }}
    .legend {{ display: flex; gap: 14px; flex-wrap: wrap; font-size: 0.82rem; color: var(--muted); }}
    .swatch {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; vertical-align: middle; margin-right: 4px; }}
    .compare {{ display: grid; grid-template-columns: 1fr 1.15fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .compare {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{
      padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033;
      display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; font-weight: 600;
    }}
    .pane-body {{ padding: 14px; max-height: 75vh; overflow: auto; background: var(--panel-2); }}
    pre.raw {{
      margin: 0; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.83rem; line-height: 1.55;
    }}
    .chunk-card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      margin-bottom: 12px; overflow: hidden;
    }}
    .chunk-head {{
      padding: 8px 12px; background: #172338; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; font-size: 0.82rem;
    }}
    .chunk-head code {{ color: var(--accent); font-weight: 600; }}
    .chunk-body {{
      padding: 10px 12px; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem; line-height: 1.5;
    }}
    .ov-prev {{ background: rgba(168,85,247,.28); border-bottom: 1px solid #a855f7; border-radius: 2px; }}
    .ov-next {{ background: rgba(34,197,94,.24); border-bottom: 1px solid #22c55e; border-radius: 2px; }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 12px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
    mark {{ background: #eab308; color: #0f172a; padding: 0 2px; border-radius: 2px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Étape 2 — Inspection du Chunking & Overlap</h1>
      <div class="sub">Visualise comment chaque page est découpée en chunks et vérifie le recouvrement (overlap) · Raccourcis : ← / →</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>

    <section class="overview-grid">
      <div class="card">
        <div style="font-weight:600; margin-bottom:10px;">Statistiques globales</div>
        <div class="kpi-grid" id="kpis"></div>
      </div>
      <div class="card">
        <div style="font-weight:600; margin-bottom:6px;">Distribution des tailles de chunks (caractères)</div>
        <div class="hist" id="histogram"></div>
      </div>
    </section>

    <section class="toolbar">
      <select id="pdf-select"></select>
      <button id="prev-btn">← Précédente</button>
      <select id="page-select"></select>
      <button id="next-btn">Suivante →</button>
      <label class="toggle">
        <input type="checkbox" id="multi-only" />
        Pages multi-chunks uniquement (voir l'overlap)
      </label>
      <input type="text" id="search-input" placeholder="Rechercher un mot..." style="margin-left:auto; min-width:200px;" />
    </section>

    <div class="legend">
      <span><span class="swatch" style="background:rgba(168,85,247,.55);"></span>Overlap avec le chunk précédent</span>
      <span><span class="swatch" style="background:rgba(34,197,94,.5);"></span>Overlap avec le chunk suivant</span>
    </div>

    <section class="compare">
      <div class="pane">
        <div class="pane-header">
          <span>Texte complet de la page</span>
          <span id="left-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body" id="page-text"></div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>Chunks générés par chunk_pages()</span>
          <span id="right-meta" style="color:var(--muted); font-weight:400;"></span>
        </div>
        <div class="pane-body" id="chunks-container"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let currentPdfIdx = 0;
    let currentPageIdx = 0;

    function escapeHtml(str) {{
      return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function highlightSearch(htmlStr, q) {{
      if (!q) return htmlStr;
      const escapedQ = q.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
      return htmlStr.replace(new RegExp(escapedQ, "gi"), m => `<mark>${{m}}</mark>`);
    }}

    function formatChunkWithOverlap(ch, q) {{
      const t = ch.text;
      const prevLen = Math.min(ch.prev_overlap || 0, t.length);
      const nextLen = Math.min(ch.next_overlap || 0, Math.max(0, t.length - prevLen));

      const partPrev = t.slice(0, prevLen);
      const partMid = t.slice(prevLen, t.length - nextLen);
      const partNext = nextLen > 0 ? t.slice(t.length - nextLen) : "";

      let out = "";
      if (partPrev) out += `<span class="ov-prev" title="Overlap avec chunk précédent (${{prevLen}} car.)">${{highlightSearch(escapeHtml(partPrev), q)}}</span>`;
      if (partMid) out += highlightSearch(escapeHtml(partMid), q);
      if (partNext) out += `<span class="ov-next" title="Overlap avec chunk suivant (${{nextLen}} car.)">${{highlightSearch(escapeHtml(partNext), q)}}</span>`;
      return out;
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") {{
        badge.innerHTML = '<span class="badge ok">✅ Chunking exécuté</span>';
      }} else if (DATA.status === "todo") {{
        badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans chunking.py</span>';
      }} else {{
        badge.innerHTML = '<span class="badge error">❌ Erreur Python</span>';
      }}

      document.getElementById("checks").innerHTML = DATA.checks.map(c => `
        <div class="card">
          <div class="check-title">${{c.ok ? "✅" : "❌"}} ${{escapeHtml(c.label)}}</div>
          <div class="check-detail">${{escapeHtml(c.detail)}}</div>
        </div>
      `).join("");

      const errEl = document.getElementById("error-container");
      errEl.innerHTML = DATA.status !== "ok"
        ? `<div class="error-box"><strong>${{escapeHtml(DATA.error_message)}}</strong>\\n\\n${{escapeHtml(DATA.error_traceback)}}</div>`
        : "";

      const s = DATA.stats;
      document.getElementById("kpis").innerHTML = [
        ["Pages lues", s.total_pages],
        ["Chunks générés", s.total_chunks],
        ["Config taille", `${{s.chunk_size_chars}} car.`],
        ["Config overlap", `${{s.chunk_overlap_chars}} car.`],
        ["Min / Moy / Max", `${{s.min_chars}} / ${{s.avg_chars}} / ${{s.max_chars}}`],
        ["Moy. ~tokens", `~${{Math.round(s.avg_chars / 4)}}`],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{val}}</div><div class="lbl">${{lbl}}</div></div>`).join("");

      const maxCnt = Math.max(1, ...DATA.histogram.map(b => b.count));
      document.getElementById("histogram").innerHTML = DATA.histogram.map(b => {{
        const h = Math.round((b.count / maxCnt) * 76);
        return `
          <div class="hist-col">
            <div class="hist-cnt">${{b.count}}</div>
            <div class="hist-bar" style="height:${{h}}px;"></div>
            <div class="hist-lbl">${{b.label}}</div>
          </div>
        `;
      }}).join("");
    }}

    function populatePdfSelect() {{
      const sel = document.getElementById("pdf-select");
      sel.innerHTML = DATA.pdfs.map((p, idx) =>
        `<option value="${{idx}}">${{escapeHtml(p.name)}} (${{p.pages_count}} p. → ${{p.chunks_count}} chunks, ${{p.multi_chunk_pages}} multi)</option>`
      ).join("");
      sel.value = String(currentPdfIdx);
    }}

    function getFilteredPages(pdf) {{
      const multiOnly = document.getElementById("multi-only").checked;
      const q = document.getElementById("search-input").value.trim().toLowerCase();
      return pdf.pages.filter(p => {{
        if (multiOnly && p.chunk_count <= 1) return false;
        if (q && !p.text.toLowerCase().includes(q)) return false;
        return true;
      }});
    }}

    function renderPageView() {{
      const pdf = DATA.pdfs[currentPdfIdx];
      if (!pdf) return;
      const pages = getFilteredPages(pdf);
      const pageSel = document.getElementById("page-select");

      if (pages.length === 0) {{
        pageSel.innerHTML = '<option>Aucune page correspondante</option>';
        document.getElementById("prev-btn").disabled = true;
        document.getElementById("next-btn").disabled = true;
        document.getElementById("page-text").innerHTML = '<div class="empty-note">Aucune page ne correspond aux filtres actuels.</div>';
        document.getElementById("chunks-container").innerHTML = '';
        return;
      }}

      if (currentPageIdx >= pages.length) currentPageIdx = pages.length - 1;
      if (currentPageIdx < 0) currentPageIdx = 0;

      pageSel.innerHTML = pages.map((p, idx) =>
        `<option value="${{idx}}">Page ${{p.page}} (${{p.chars}} car. → ${{p.chunk_count}} chunk${{p.chunk_count > 1 ? 's' : ''}})</option>`
      ).join("");
      pageSel.value = String(currentPageIdx);

      const page = pages[currentPageIdx];
      const q = document.getElementById("search-input").value.trim();

      document.getElementById("prev-btn").disabled = currentPageIdx === 0;
      document.getElementById("next-btn").disabled = currentPageIdx === pages.length - 1;

      document.getElementById("left-meta").textContent = `${{pdf.name}} — Page ${{page.page}} (${{page.chars}} car.)`;
      document.getElementById("page-text").innerHTML = `<pre class="raw">${{highlightSearch(escapeHtml(page.text), q)}}</pre>`;

      document.getElementById("right-meta").textContent = `${{page.chunk_count}} chunk(s)`;
      const chunksEl = document.getElementById("chunks-container");
      if (page.chunks.length === 0) {{
        chunksEl.innerHTML = '<div class="empty-note">Aucun chunk généré pour cette page (implémente <code>chunk_pages()</code> dans <code>src/rag_sc26/chunking.py</code>).</div>';
      }} else {{
        chunksEl.innerHTML = page.chunks.map(ch => `
          <div class="chunk-card">
            <div class="chunk-head">
              <code>${{escapeHtml(ch.chunk_id)}}</code>
              <span style="color:var(--muted);">${{ch.chars}} car. (~${{ch.approx_tokens}} tokens)${{ch.prev_overlap ? ` · ⬅️ ${{ch.prev_overlap}}` : ''}}${{ch.next_overlap ? ` · ➡️ ${{ch.next_overlap}}` : ''}}</span>
            </div>
            <div class="chunk-body">${{formatChunkWithOverlap(ch, q)}}</div>
          </div>
        `).join("");
      }}
    }}

    document.getElementById("pdf-select").addEventListener("change", e => {{
      currentPdfIdx = Number(e.target.value);
      currentPageIdx = 0;
      renderPageView();
    }});
    document.getElementById("page-select").addEventListener("change", e => {{
      currentPageIdx = Number(e.target.value);
      renderPageView();
    }});
    document.getElementById("prev-btn").addEventListener("click", () => {{ currentPageIdx--; renderPageView(); }});
    document.getElementById("next-btn").addEventListener("click", () => {{ currentPageIdx++; renderPageView(); }});
    document.getElementById("multi-only").addEventListener("change", () => {{ currentPageIdx = 0; renderPageView(); }});
    document.getElementById("search-input").addEventListener("input", () => {{ currentPageIdx = 0; renderPageView(); }});
    document.addEventListener("keydown", e => {{
      if (document.activeElement.tagName === "INPUT") return;
      if (e.key === "ArrowLeft") {{ currentPageIdx--; renderPageView(); }}
      if (e.key === "ArrowRight") {{ currentPageIdx++; renderPageView(); }}
    }});

    renderHeader();
    populatePdfSelect();
    renderPageView();
  </script>
</body>
</html>
"""


def _pca_2d(embeddings: list[list[float]]) -> list[tuple[float, float]]:
    """Projette des vecteurs haute dimension en 2D via PCA (SVD NumPy) pour visualisation."""
    import numpy as np

    if not embeddings:
        return []
    mat = np.asarray(embeddings, dtype=np.float64)
    if mat.shape[0] == 1:
        return [(0.0, 0.0)]
    centered = mat - mat.mean(axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    coords = centered @ vt[:2].T
    if coords.shape[1] == 1:
        coords = np.hstack([coords, np.zeros((coords.shape[0], 1))])
    return [(round(float(x), 4), round(float(y), 4)) for x, y in coords]


def _top_neighbors(embeddings: list[list[float]], ids: list[str], k: int = 3) -> dict[str, list[dict]]:
    """Calcule les `k` voisins les plus proches en similarité cosinus pour chaque vecteur."""
    import numpy as np

    if len(embeddings) <= 1:
        return {cid: [] for cid in ids}
    mat = np.asarray(embeddings, dtype=np.float64)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    normed = mat / norms
    sim = normed @ normed.T
    np.fill_diagonal(sim, -2.0)

    neighbors: dict[str, list[dict]] = {}
    top_k = min(k, len(ids) - 1)
    for i, cid in enumerate(ids):
        top_idx = np.argsort(sim[i])[::-1][:top_k]
        neighbors[cid] = [
            {"chunk_id": ids[int(j)], "score": round(float(sim[i, j]), 4)}
            for j in top_idx
        ]
    return neighbors


def _run_step3_checks(
    api_key_ok: bool,
    expected_count: int,
    indexed_count: int | None,
    chroma_count: int,
    vector_dim: int,
    meta_ok: bool,
    error: Exception | None,
) -> list[dict]:
    """Vérifications pédagogiques sur l'indexation ChromaDB."""
    if error is not None or indexed_count is None:
        return [
            {
                "label": "Clé GEMINI_API_KEY configurée (.env)",
                "ok": api_key_ok,
                "detail": "Clé détectée" if api_key_ok else "Absente ou placeholder dans .env",
            },
            {
                "label": "Fonction index_chunks() implémentée",
                "ok": False,
                "detail": str(error) if error else "Aucune valeur retournée",
            },
            {"label": "Collection ChromaDB persistée", "ok": False, "detail": "En attente"},
            {"label": "Vecteurs d'embeddings valides", "ok": False, "detail": "En attente"},
            {"label": "Métadonnées source & page enregistrées", "ok": False, "detail": "En attente"},
        ]

    return [
        {
            "label": "Clé GEMINI_API_KEY configurée (.env)",
            "ok": api_key_ok,
            "detail": "Clé détectée" if api_key_ok else "Absente ou placeholder dans .env",
        },
        {
            "label": "Fonction index_chunks() implémentée",
            "ok": indexed_count == expected_count and indexed_count > 0,
            "detail": f"{indexed_count}/{expected_count} chunks retournés",
        },
        {
            "label": "Collection ChromaDB persistée",
            "ok": chroma_count >= expected_count and chroma_count > 0,
            "detail": f"{chroma_count} entrée(s) lues depuis ChromaDB",
        },
        {
            "label": "Vecteurs d'embeddings valides",
            "ok": vector_dim > 0,
            "detail": f"Dimension = {vector_dim}" if vector_dim > 0 else "Aucun vecteur trouvé",
        },
        {
            "label": "Métadonnées source & page enregistrées",
            "ok": meta_ok,
            "detail": "source + page présents sur tous les chunks" if meta_ok else "Métadonnées incomplètes",
        },
    ]


def visualize_step3(
    load_pdfs_fn: Callable[[Path], list[DocumentPage]],
    chunk_pages_fn: Callable[[list[DocumentPage], int, int], list[Chunk]],
    index_chunks_fn: Callable[[list[Chunk], Settings], int],
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Exécute l'indexation, lit ChromaDB, calcule la carte PCA 2D et ouvre le rapport HTML."""
    import os
    import time
    import chromadb

    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    api_key_ok = bool(api_key) and api_key != "remplace_par_ta_cle"

    pages: list[DocumentPage] = []
    chunks: list[Chunk] = []
    indexed_count: int | None = None
    error: Exception | None = None
    error_tb = ""
    elapsed_s = 0.0

    t0 = time.perf_counter()
    try:
        pages = load_pdfs_fn(settings.pdfs_dir)
        chunks = chunk_pages_fn(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
        indexed_count = index_chunks_fn(chunks, settings)
    except Exception as exc:
        error = exc
        error_tb = traceback.format_exc()
    elapsed_s = round(time.perf_counter() - t0, 2)

    # Relit la collection ChromaDB pour inspecter ce qui est réellement stocké sur disque
    points: list[dict] = []
    chroma_count = 0
    vector_dim = 0
    meta_ok = False
    by_source: dict[str, int] = {}

    if error is None and settings.chroma_dir.exists():
        try:
            client = chromadb.PersistentClient(path=str(settings.chroma_dir))
            col = client.get_collection(name=settings.collection_name)
            chroma_count = col.count()
            raw = col.get(include=["embeddings", "documents", "metadatas"])
            ids = raw.get("ids") or []
            embs = raw.get("embeddings")
            docs = raw.get("documents") or []
            metas = raw.get("metadatas") or []

            embs_list = [list(map(float, e)) for e in embs] if embs is not None else []
            if embs_list:
                vector_dim = len(embs_list[0])

            meta_ok = len(metas) == len(ids) and len(ids) > 0 and all(
                isinstance(m, dict) and "source" in m and "page" in m for m in metas
            )

            coords = _pca_2d(embs_list) if embs_list else [(0.0, 0.0)] * len(ids)
            neighbors = _top_neighbors(embs_list, ids, k=3) if embs_list else {}

            for i, cid in enumerate(ids):
                m = metas[i] if i < len(metas) and isinstance(metas[i], dict) else {}
                src = str(m.get("source", "inconnu"))
                by_source[src] = by_source.get(src, 0) + 1
                vec_preview = [round(v, 4) for v in embs_list[i][:12]] if i < len(embs_list) else []
                points.append(
                    {
                        "chunk_id": cid,
                        "source": src,
                        "page": m.get("page", "?"),
                        "metadata": m,
                        "text": docs[i] if i < len(docs) else "",
                        "x": coords[i][0],
                        "y": coords[i][1],
                        "vec_preview": vec_preview,
                        "neighbors": neighbors.get(cid, []),
                    }
                )
        except Exception as read_exc:
            error = read_exc
            error_tb = traceback.format_exc()

    checks = _run_step3_checks(
        api_key_ok=api_key_ok,
        expected_count=len(chunks),
        indexed_count=indexed_count,
        chroma_count=chroma_count,
        vector_dim=vector_dim,
        meta_ok=meta_ok,
        error=error,
    )

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": {
            "pages": len(pages),
            "chunks": len(chunks),
            "chroma_count": chroma_count,
            "vector_dim": vector_dim,
            "embedding_model": settings.embedding_model,
            "collection_name": settings.collection_name,
            "elapsed_s": elapsed_s,
            "by_source": by_source,
        },
        "points": points,
    }

    html_content = _build_step3_html(payload)
    out_path = REPORTS_DIR / "step3_index.html"
    out_path.write_text(html_content, encoding="utf-8")

    if error is None and chroma_count > 0:
        try:
            from rag_sc26.explore_embeddings import generate_embeddings_explorer

            generate_embeddings_explorer(settings=settings, open_browser=False)
        except Exception:
            pass

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Étape 3 : {passed}/{len(checks)} réussies.")
    print(f"Rapport interactif généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_step3_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Étape 3 : Embeddings & ChromaDB</title>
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
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 18px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px;
      padding: 14px 16px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.84rem;
      white-space: pre-wrap; overflow-x: auto;
    }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.15rem; font-weight: 700; color: var(--accent); word-break: break-word; }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .workspace {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 1000px) {{ .workspace {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{
      padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033;
      display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
      font-size: 0.88rem; font-weight: 600;
    }}
    .pane-body {{ padding: 14px; background: var(--panel-2); }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 10px; font-size: 0.8rem; color: var(--muted); }}
    .dot-swatch {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }}
    svg#pca-plot {{ width: 100%; height: 430px; background: #070d19; border: 1px solid var(--border); border-radius: 8px; display: block; }}
    circle.pt {{ cursor: pointer; transition: r .1s; }}
    circle.pt:hover {{ stroke: #fff; stroke-width: 2; }}
    circle.pt.selected {{ stroke: #fff; stroke-width: 2.5; }}
    .vec-bars {{ display: flex; align-items: center; gap: 4px; height: 46px; margin: 8px 0 12px 0; }}
    .vec-bar-wrap {{ flex: 1; display: flex; flex-direction: column; align-items: center; font-size: 0.68rem; color: var(--muted); }}
    .vec-bar {{ width: 100%; border-radius: 2px; min-height: 2px; }}
    .neighbor-btn {{
      display: flex; justify-content: space-between; width: 100%; text-align: left;
      background: var(--panel); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 6px 10px; margin-bottom: 6px; cursor: pointer; font-size: 0.82rem;
    }}
    .neighbor-btn:hover {{ border-color: var(--accent); }}
    pre.chunk-txt {{
      margin: 8px 0 0 0; padding: 10px; background: #070d19; border: 1px solid var(--border);
      border-radius: 6px; max-height: 240px; overflow: auto; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.8rem; line-height: 1.5;
    }}
    select, input[type="text"] {{
      background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 6px 10px; font-size: 0.85rem;
    }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Étape 3 — Inspection Embeddings Gemini & ChromaDB</h1>
      <div class="sub">Explore ta base vectorielle locale : carte sémantique 2D (PCA), voisins les plus proches en cosinus et aperçu des vecteurs</div>
    </div>
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
      <a href="embeddings_explorer.html" style="text-decoration:none; padding:6px 12px; border-radius:8px; background:rgba(56,189,248,.16); color:var(--accent); border:1px solid rgba(56,189,248,.45); font-size:0.84rem; font-weight:600;">Explorateur approfondi (3D, Cosinus, Matrice) →</a>
      <div id="status-badge"></div>
    </div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>

    <section class="card">
      <div class="kpi-grid" id="kpis"></div>
    </section>

    <section class="workspace">
      <div class="pane">
        <div class="pane-header">
          <span>Carte sémantique 2D des chunks (PCA)</span>
          <div style="display:flex; gap:8px;">
            <select id="source-filter"></select>
            <input type="text" id="search-input" placeholder="Filtrer par mot..." />
          </div>
        </div>
        <div class="pane-body">
          <div class="legend" id="legend"></div>
          <svg id="pca-plot" viewBox="0 0 600 420"></svg>
          <div style="font-size:0.78rem; color:var(--muted); margin-top:8px;">
            Astuce : deux points proches sur cette carte ont des embeddings proches en sens. Clique sur un point pour inspecter son vecteur et ses 3 plus proches voisins.
          </div>
        </div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>Inspecteur du chunk sélectionné</span>
          <span id="sel-id" style="color:var(--accent); font-family:monospace; font-size:0.82rem;"></span>
        </div>
        <div class="pane-body" id="inspector"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    const PALETTE = ["#38bdf8", "#a855f7", "#22c55e", "#f59e0b", "#f43f5e", "#14b8a6"];
    let selectedId = DATA.points.length ? DATA.points[0].chunk_id : null;

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    const sources = [...new Set(DATA.points.map(p => p.source))].sort();
    const colorMap = Object.fromEntries(sources.map((s, i) => [s, PALETTE[i % PALETTE.length]]));

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") badge.innerHTML = '<span class="badge ok">✅ Indexation réussie</span>';
      else if (DATA.status === "todo") badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans index.py</span>';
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
        ["Chunks préparés", s.chunks],
        ["Stockés ChromaDB", s.chroma_count],
        ["Dimension vecteur", s.vector_dim || "—"],
        ["Modèle embedding", s.embedding_model],
        ["Collection", s.collection_name],
        ["Temps total", `${{s.elapsed_s}} s`],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{escapeHtml(val)}}</div><div class="lbl">${{lbl}}</div></div>`).join("");

      const sel = document.getElementById("source-filter");
      sel.innerHTML = '<option value="__all__">Tous les PDF</option>' +
        sources.map(src => `<option value="${{escapeHtml(src)}}">${{escapeHtml(src)}} (${{s.by_source[src] || 0}})</option>`).join("");

      document.getElementById("legend").innerHTML = sources.map(src =>
        `<span><span class="dot-swatch" style="background:${{colorMap[src]}}"></span>${{escapeHtml(src)}}</span>`
      ).join("");
    }}

    function getFilteredPoints() {{
      const src = document.getElementById("source-filter").value;
      const q = document.getElementById("search-input").value.trim().toLowerCase();
      return DATA.points.filter(p => {{
        if (src !== "__all__" && p.source !== src) return false;
        if (q && !p.text.toLowerCase().includes(q) && !p.chunk_id.toLowerCase().includes(q)) return false;
        return true;
      }});
    }}

    function renderPlot() {{
      const svg = document.getElementById("pca-plot");
      const pts = getFilteredPoints();
      if (!pts.length) {{
        svg.innerHTML = '<text x="300" y="210" text-anchor="middle" fill="#94a3b8" font-size="14">Aucun vecteur indexé à afficher (implémente index.py)</text>';
        renderInspector();
        return;
      }}

      const xs = DATA.points.map(p => p.x);
      const ys = DATA.points.map(p => p.y);
      const minX = Math.min(...xs), maxX = Math.max(...xs);
      const minY = Math.min(...ys), maxY = Math.max(...ys);
      const pad = 34;
      const scaleX = x => maxX === minX ? 300 : pad + ((x - minX) / (maxX - minX)) * (600 - 2 * pad);
      const scaleY = y => maxY === minY ? 210 : (420 - pad) - ((y - minY) / (maxY - minY)) * (420 - 2 * pad);

      svg.innerHTML = pts.map(p => {{
        const cx = scaleX(p.x).toFixed(1);
        const cy = scaleY(p.y).toFixed(1);
        const isSel = p.chunk_id === selectedId;
        return `<circle class="pt ${{isSel ? 'selected' : ''}}" data-id="${{escapeHtml(p.chunk_id)}}" cx="${{cx}}" cy="${{cy}}" r="${{isSel ? 7 : 4.5}}" fill="${{colorMap[p.source] || '#38bdf8'}}" fill-opacity="${{isSel ? 1 : 0.78}}"><title>${{escapeHtml(p.chunk_id)}} (p.${{p.page}})</title></circle>`;
      }}).join("");

      svg.querySelectorAll("circle.pt").forEach(el => {{
        el.addEventListener("click", () => {{
          selectedId = el.dataset.id;
          renderPlot();
          renderInspector();
        }});
      }});
    }}

    function renderInspector() {{
      const el = document.getElementById("inspector");
      const pt = DATA.points.find(p => p.chunk_id === selectedId);
      if (!pt) {{
        document.getElementById("sel-id").textContent = "";
        el.innerHTML = '<div class="empty-note">Implémente <code>embed_texts()</code> et <code>index_chunks()</code> dans <code>src/rag_sc26/index.py</code> puis relance pour inspecter tes embeddings ici.</div>';
        return;
      }}

      document.getElementById("sel-id").textContent = pt.chunk_id;
      const maxAbs = Math.max(0.0001, ...pt.vec_preview.map(v => Math.abs(v)));
      const bars = pt.vec_preview.map((v, i) => {{
        const h = Math.max(3, Math.round((Math.abs(v) / maxAbs) * 28));
        const col = v >= 0 ? "#38bdf8" : "#f43f5e";
        return `<div class="vec-bar-wrap" title="dim ${{i}} : ${{v}}"><div class="vec-bar" style="height:${{h}}px; background:${{col}};"></div><span>d${{i}}</span></div>`;
      }}).join("");

      const neighHtml = pt.neighbors.length
        ? pt.neighbors.map(n => `
            <button class="neighbor-btn" data-id="${{escapeHtml(n.chunk_id)}}">
              <code>${{escapeHtml(n.chunk_id)}}</code>
              <span style="color:var(--ok);">cosinus = ${{n.score}}</span>
            </button>
          `).join("")
        : '<div style="color:var(--muted); font-size:0.82rem;">Pas de voisins disponibles.</div>';

      el.innerHTML = `
        <div style="font-size:0.84rem; color:var(--muted); margin-bottom:8px;">
          <strong>Source :</strong> ${{escapeHtml(pt.source)}} · <strong>Page :</strong> ${{escapeHtml(pt.page)}}
        </div>
        <div style="font-size:0.82rem; font-weight:600;">Aperçu des 12 premières dimensions du vecteur (bleu &ge; 0, rouge &lt; 0) :</div>
        <div class="vec-bars">${{bars}}</div>
        <div style="font-size:0.82rem; font-weight:600; margin-bottom:6px;">Top 3 chunks les plus proches (similarité cosinus) :</div>
        ${{neighHtml}}
        <div style="font-size:0.82rem; font-weight:600; margin-top:10px;">Texte stocké dans ChromaDB :</div>
        <pre class="chunk-txt">${{escapeHtml(pt.text)}}</pre>
      `;

      el.querySelectorAll(".neighbor-btn").forEach(btn => {{
        btn.addEventListener("click", () => {{
          selectedId = btn.dataset.id;
          renderPlot();
          renderInspector();
        }});
      }});
    }}

    document.getElementById("source-filter").addEventListener("change", renderPlot);
    document.getElementById("search-input").addEventListener("input", renderPlot);

    renderHeader();
    renderPlot();
    renderInspector();
  </script>
</body>
</html>
"""


def _load_sample_queries(settings: Settings, limit: int = 5) -> list[dict]:
    """Charge un échantillon varié de questions depuis le Golden Dataset (filtré aux PDF présents)."""
    candidates = [
        ROOT_DIR / "data" / "rag-evaluation-dataset.json",
        settings.golden_dataset_path,
    ]
    available_pdfs = {p.name for p in settings.pdfs_dir.glob("*.pdf")}

    for path in candidates:
        if not path.exists():
            continue
        try:
            items = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(items, list):
            continue

        eligible = [
            it
            for it in items
            if isinstance(it, dict)
            and it.get("question")
            and (not available_pdfs or it.get("source_doc") in available_pdfs)
        ]
        # Prend un mix varié de catégories / documents
        picked: list[dict] = []
        seen_cats: set[str] = set()
        for it in eligible:
            cat = str(it.get("category", "autre"))
            if cat not in seen_cats and len(picked) < limit:
                picked.append(it)
                seen_cats.add(cat)
        for it in eligible:
            if it not in picked and len(picked) < limit:
                picked.append(it)
        if picked:
            return picked

    return [
        {
            "category": "demo",
            "question": "Comment les agents ClusterCockpit s'authentifient-ils ?",
            "source_doc": None,
            "page": None,
            "expected_quote": None,
        }
    ]


def _run_step4_checks(
    chroma_count: int,
    query_results: list[dict],
    top_k: int,
    error: Exception | None,
) -> list[dict]:
    """Vérifications pédagogiques sur `retrieve()`."""
    if error is not None:
        return [
            {
                "label": "Collection ChromaDB prête",
                "ok": chroma_count > 0,
                "detail": f"{chroma_count} chunks disponibles" if chroma_count > 0 else "Base ChromaDB vide ou absente",
            },
            {
                "label": "Fonction retrieve() implémentée",
                "ok": False,
                "detail": str(error),
            },
            {"label": f"Nombre de résultats respecté (<= {top_k})", "ok": False, "detail": "En attente"},
            {"label": "Scores cosinus décroissants", "ok": False, "detail": "En attente"},
            {"label": "Précision sur l'échantillon (Hit@k)", "ok": False, "detail": "En attente"},
        ]

    all_non_empty = len(query_results) > 0 and all(len(q["results"]) > 0 for q in query_results)
    count_ok = all(0 < len(q["results"]) <= top_k for q in query_results)
    sorted_ok = all(
        all(a["score"] >= b["score"] - 1e-6 for a, b in zip(q["results"], q["results"][1:]))
        for q in query_results
    )

    labeled = [q for q in query_results if q.get("expected_doc") and q.get("expected_page") is not None]
    hits = sum(1 for q in labeled if q.get("hit_rank") is not None)

    return [
        {
            "label": "Collection ChromaDB prête",
            "ok": chroma_count > 0,
            "detail": f"{chroma_count} chunks disponibles",
        },
        {
            "label": "Fonction retrieve() implémentée",
            "ok": all_non_empty,
            "detail": f"{len(query_results)} requête(s) exécutée(s) sans erreur",
        },
        {
            "label": f"Nombre de résultats respecté (<= {top_k})",
            "ok": count_ok,
            "detail": f"OK (top_k={top_k})" if count_ok else "Nombre de chunks retournés inattendu",
        },
        {
            "label": "Scores cosinus décroissants",
            "ok": sorted_ok and all_non_empty,
            "detail": "Triés du plus proche au moins proche" if sorted_ok else "Les scores ne sont pas décroissants (vérifie 1.0 - distance)",
        },
        {
            "label": f"Hit@{top_k} sur l'échantillon Golden Dataset",
            "ok": (hits > 0) if labeled else True,
            "detail": (
                f"{hits}/{len(labeled)} pages cibles retrouvées dans le top-{top_k}"
                if labeled
                else "Question personnalisée (pas de vérité terrain)"
            ),
        },
    ]


def visualize_step4(
    retrieve_fn: Callable[[str, Settings, int | None], list[RetrievedChunk]],
    custom_question: str | None = None,
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Exécute `retrieve` sur un échantillon du Golden Dataset (ou une question perso) et ouvre le HTML."""
    import time
    import chromadb

    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    chroma_count = 0
    if settings.chroma_dir.exists():
        try:
            c_client = chromadb.PersistentClient(path=str(settings.chroma_dir))
            chroma_count = c_client.get_collection(name=settings.collection_name).count()
        except Exception:
            chroma_count = 0

    if custom_question:
        samples = [
            {
                "category": "personnalisée",
                "question": custom_question,
                "source_doc": None,
                "page": None,
                "expected_quote": None,
            }
        ]
    else:
        samples = _load_sample_queries(settings, limit=5)

    query_results: list[dict] = []
    error: Exception | None = None
    error_tb = ""

    for item in samples:
        q_text = item["question"]
        exp_doc = item.get("source_doc")
        exp_page = item.get("page")
        targets: set[tuple[str, int]] = set()
        if exp_doc and exp_page is not None:
            targets.add((exp_doc, exp_page))
        if exp_doc and item.get("pages"):
            targets.update((exp_doc, p) for p in item["pages"])
        for ref in item.get("cross_doc_refs") or []:
            targets.update((ref["source_doc"], p) for p in ref.get("pages", []))

        t0 = time.perf_counter()
        try:
            retrieved = retrieve_fn(q_text, settings, settings.top_k)
        except Exception as exc:
            error = exc
            error_tb = traceback.format_exc()
            break
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)

        hit_rank = None
        res_payload = []
        for rank, rc in enumerate(retrieved, start=1):
            is_exact = (rc.chunk.source, rc.chunk.page) in targets
            is_same_doc = bool(exp_doc and rc.chunk.source == exp_doc)
            if is_exact and hit_rank is None:
                hit_rank = rank
            res_payload.append(
                {
                    "rank": rank,
                    "chunk_id": rc.chunk.chunk_id,
                    "source": rc.chunk.source,
                    "page": rc.chunk.page,
                    "score": round(float(rc.score), 4),
                    "text": rc.chunk.text,
                    "is_exact": is_exact,
                    "is_same_doc": is_same_doc,
                }
            )

        query_results.append(
            {
                "category": item.get("category", "autre"),
                "question": q_text,
                "expected_doc": exp_doc,
                "expected_page": exp_page,
                "expected_quote": item.get("expected_quote"),
                "latency_ms": latency_ms,
                "hit_rank": hit_rank,
                "results": res_payload,
            }
        )

    checks = _run_step4_checks(chroma_count, query_results, settings.top_k, error)

    labeled = [q for q in query_results if q.get("expected_doc") and q.get("expected_page") is not None]
    hits = sum(1 for q in labeled if q.get("hit_rank") is not None)
    hit_rate = round((hits / len(labeled)) * 100, 1) if labeled else None
    mrr = round(
        sum((1.0 / q["hit_rank"]) if q["hit_rank"] else 0.0 for q in labeled) / len(labeled),
        3,
    ) if labeled else None
    avg_latency = round(
        sum(q["latency_ms"] for q in query_results) / len(query_results), 1
    ) if query_results else 0.0

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": {
            "chroma_count": chroma_count,
            "top_k": settings.top_k,
            "queries_count": len(query_results) if error is None else len(samples),
            "hit_rate": hit_rate,
            "mrr": mrr,
            "avg_latency_ms": avg_latency,
        },
        "queries": query_results,
    }

    html_content = _build_step4_html(payload)
    out_path = REPORTS_DIR / "step4_retrieve.html"
    out_path.write_text(html_content, encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Étape 4 : {passed}/{len(checks)} réussies.")
    print(f"Rapport interactif généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_step4_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Étape 4 : Inspection Retrieval</title>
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
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 18px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px;
      padding: 14px 16px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.84rem;
      white-space: pre-wrap; overflow-x: auto;
    }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.2rem; font-weight: 700; color: var(--accent); }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .workspace {{ display: grid; grid-template-columns: 380px 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .workspace {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{
      padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033;
      display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; font-weight: 600;
    }}
    .pane-body {{ padding: 12px; background: var(--panel-2); max-height: 75vh; overflow: auto; }}
    .q-item {{
      width: 100%; text-align: left; background: var(--panel); color: var(--text);
      border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px;
      cursor: pointer; display: block;
    }}
    .q-item:hover {{ border-color: var(--accent); }}
    .q-item.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    .q-meta {{ display: flex; justify-content: space-between; font-size: 0.76rem; color: var(--muted); margin-bottom: 5px; }}
    .q-text {{ font-size: 0.86rem; line-height: 1.4; }}
    .truth-box {{
      background: rgba(56,189,248,.08); border: 1px solid rgba(56,189,248,.35);
      border-radius: 8px; padding: 12px 14px; margin-bottom: 14px; font-size: 0.85rem;
    }}
    .truth-box blockquote {{
      margin: 6px 0 0 0; padding-left: 10px; border-left: 3px solid var(--accent);
      color: #cbd5e1; font-style: italic;
    }}
    .res-card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      margin-bottom: 12px; overflow: hidden;
    }}
    .res-card.exact {{ border-color: var(--ok); box-shadow: 0 0 0 1px rgba(34,197,94,.4); }}
    .res-head {{
      padding: 8px 12px; background: #172338; border-bottom: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
      font-size: 0.82rem;
    }}
    .score-wrap {{ display: flex; align-items: center; gap: 8px; min-width: 160px; }}
    .score-bar-bg {{ flex: 1; height: 8px; background: #0f172a; border-radius: 999px; overflow: hidden; }}
    .score-bar-fill {{ height: 100%; background: linear-gradient(90deg, #0284c7, #22c55e); }}
    .pill {{ padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 600; }}
    .pill.hit {{ background: rgba(34,197,94,.18); color: var(--ok); }}
    .pill.doc {{ background: rgba(245,158,11,.18); color: var(--warn); }}
    pre.res-txt {{
      margin: 0; padding: 10px 12px; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.81rem; line-height: 1.5;
    }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Étape 4 — Inspection du Retrieval (Recherche sémantique top-k)</h1>
      <div class="sub">Teste ta fonction <code>retrieve()</code> sur ton Golden Dataset et inspecte les scores cosinus, les rangs et les pages cibles</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>

    <section class="card">
      <div class="kpi-grid" id="kpis"></div>
    </section>

    <section class="workspace">
      <div class="pane">
        <div class="pane-header">
          <span>Questions testées</span>
          <span style="color:var(--muted); font-weight:400;" id="q-count"></span>
        </div>
        <div class="pane-body" id="q-list"></div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>Résultats top-k retournés par retrieve()</span>
          <span style="color:var(--muted); font-weight:400;" id="res-meta"></span>
        </div>
        <div class="pane-body" id="res-detail"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let selectedIdx = 0;

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") badge.innerHTML = '<span class="badge ok">✅ Retrieval exécuté</span>';
      else if (DATA.status === "todo") badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans retrieve.py</span>';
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
        ["Chunks en base", s.chroma_count],
        ["top_k", s.top_k],
        ["Questions testées", s.queries_count],
        ["Hit@k (échantillon)", s.hit_rate !== null ? `${{s.hit_rate}} %` : "—"],
        ["MRR (échantillon)", s.mrr !== null ? s.mrr : "—"],
        ["Latence moyenne", `${{s.avg_latency_ms}} ms`],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{escapeHtml(val)}}</div><div class="lbl">${{lbl}}</div></div>`).join("");
    }}

    function renderList() {{
      const listEl = document.getElementById("q-list");
      document.getElementById("q-count").textContent = `${{DATA.queries.length}} question(s)`;
      if (!DATA.queries.length) {{
        listEl.innerHTML = '<div class="empty-note">Implémente <code>retrieve()</code> dans <code>src/rag_sc26/retrieve.py</code> puis relance.</div>';
        return;
      }}
      listEl.innerHTML = DATA.queries.map((q, idx) => {{
        let statusTag = "🔍 Perso";
        if (q.expected_doc) {{
          statusTag = q.hit_rank ? `✅ Hit #${{q.hit_rank}}` : "❌ Miss";
        }}
        return `
          <button class="q-item ${{idx === selectedIdx ? 'active' : ''}}" data-idx="${{idx}}">
            <div class="q-meta">
              <span>${{escapeHtml(q.category)}} · ${{q.latency_ms}} ms</span>
              <strong>${{statusTag}}</strong>
            </div>
            <div class="q-text">${{escapeHtml(q.question)}}</div>
          </button>
        `;
      }}).join("");

      listEl.querySelectorAll(".q-item").forEach(btn => {{
        btn.addEventListener("click", () => {{
          selectedIdx = Number(btn.dataset.idx);
          renderList();
          renderDetail();
        }});
      }});
    }}

    function renderDetail() {{
      const el = document.getElementById("res-detail");
      const q = DATA.queries[selectedIdx];
      if (!q) {{
        document.getElementById("res-meta").textContent = "";
        el.innerHTML = '<div class="empty-note">Aucun résultat à inspecter pour le moment.</div>';
        return;
      }}

      document.getElementById("res-meta").textContent = `${{q.results.length}} chunk(s) · ${{q.latency_ms}} ms`;

      let html = "";
      if (q.expected_doc) {{
        html += `
          <div class="truth-box">
            <div><strong>Vérité terrain (Golden Dataset) :</strong> <code>${{escapeHtml(q.expected_doc)}}</code> — <strong>Page ${{q.expected_page}}</strong></div>
            ${{q.expected_quote ? `<blockquote>${{escapeHtml(q.expected_quote)}}</blockquote>` : ""}}
          </div>
        `;
      }}

      html += q.results.map(r => {{
        const pct = Math.max(0, Math.min(100, Math.round(r.score * 100)));
        const tag = r.is_exact
          ? '<span class="pill hit">🎯 PAGE CIBLE TROUVÉE</span>'
          : (r.is_same_doc ? '<span class="pill doc">📄 Bon document</span>' : "");
        return `
          <div class="res-card ${{r.is_exact ? 'exact' : ''}}">
            <div class="res-head">
              <div><strong>#${{r.rank}}</strong> · <code>${{escapeHtml(r.source)}}</code> (p. ${{r.page}}) ${{tag}}</div>
              <div class="score-wrap">
                <div class="score-bar-bg"><div class="score-bar-fill" style="width:${{pct}}%;"></div></div>
                <strong>${{r.score}}</strong>
              </div>
            </div>
            <pre class="res-txt">${{escapeHtml(r.text)}}</pre>
          </div>
        `;
      }}).join("");

      el.innerHTML = html;
    }}

    renderHeader();
    renderList();
    renderDetail();
  </script>
</body>
</html>
"""


def _extract_citations(text: str) -> list[dict]:
    """Extrait les citations au format [fichier.pdf, p. X] depuis la réponse."""
    import re

    pattern = re.compile(r"\[([^,\[\]]+\.pdf)\s*,\s*p\.\s*(\d+)\]", re.IGNORECASE)
    return [{"raw": m.group(0), "source": m.group(1).strip(), "page": int(m.group(2))} for m in pattern.finditer(text)]


def _run_step5_checks(
    format_ok: bool,
    format_detail: str,
    runs: list[dict],
    traces_count: int,
    error: Exception | None,
) -> list[dict]:
    """Vérifications pédagogiques sur `format_context` et `generate_answer`."""
    if error is not None:
        return [
            {"label": "Fonction format_context() valide", "ok": format_ok, "detail": format_detail},
            {"label": "Fonction generate_answer() implémentée", "ok": False, "detail": str(error)},
            {"label": "Citations [fichier.pdf, p. X] présentes", "ok": False, "detail": "En attente"},
            {"label": "Traces JSON sauvegardées (traces/)", "ok": traces_count > 0, "detail": f"{traces_count} trace(s) détectée(s)"},
            {"label": "Latence & tokens renseignés", "ok": False, "detail": "En attente"},
        ]

    answerable_runs = [r for r in runs if r.get("answerable", True)]
    cited_runs = [r for r in answerable_runs if len(r.get("citations", [])) > 0]
    citations_ok = len(answerable_runs) > 0 and len(cited_runs) == len(answerable_runs)
    metrics_ok = len(runs) > 0 and all(
        r["latency_ms"] > 0 and r["prompt_tokens"] is not None and r["output_tokens"] is not None
        for r in runs
    )

    return [
        {"label": "Fonction format_context() valide", "ok": format_ok, "detail": format_detail},
        {
            "label": "Fonction generate_answer() implémentée",
            "ok": len(runs) > 0 and all(bool(r["answer"].strip()) for r in runs),
            "detail": f"{len(runs)} réponse(s) générée(s)",
        },
        {
            "label": "Citations [fichier.pdf, p. X] présentes",
            "ok": citations_ok,
            "detail": f"{len(cited_runs)}/{len(answerable_runs)} question(s) avec citations valides",
        },
        {
            "label": "Traces JSON sauvegardées (traces/)",
            "ok": traces_count > 0,
            "detail": f"{traces_count} fichier(s) JSON dans traces/",
        },
        {
            "label": "Latence & tokens renseignés",
            "ok": metrics_ok,
            "detail": "latency_ms + prompt_tokens + output_tokens OK" if metrics_ok else "Vérifie usage_metadata et latency_ms",
        },
    ]


def visualize_step5(
    retrieve_fn: Callable[[str, Settings, int | None], list[RetrievedChunk]],
    format_context_fn: Callable[[list[RetrievedChunk]], str],
    generate_answer_fn: Callable[[str, list[RetrievedChunk], Settings], GenerationTrace],
    custom_question: str | None = None,
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Teste `format_context` + `generate_answer` (2 questions Golden Dataset + 1 hors-corpus) et ouvre le HTML."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Test unitaire rapide de format_context
    sample_rc = RetrievedChunk(
        chunk=Chunk(
            chunk_id="demo.pdf::p4::c0",
            source="demo.pdf",
            page=4,
            chunk_index=0,
            text="Extrait de démonstration.",
        ),
        score=0.9,
    )
    format_ok = False
    format_detail = ""
    try:
        ctx_out = format_context_fn([sample_rc])
        if isinstance(ctx_out, str) and "demo.pdf" in ctx_out and "4" in ctx_out and "Extrait de démonstration." in ctx_out:
            format_ok = True
            format_detail = "Format [Source: ..., p. ...] vérifié"
        else:
            format_detail = "Doit retourner une str contenant source, page et texte"
    except Exception as f_exc:
        format_detail = str(f_exc)

    # 2) Prépare les questions de test
    if custom_question:
        samples = [
            {
                "category": "personnalisée",
                "question": custom_question,
                "expected_answer": None,
                "source_doc": None,
                "page": None,
                "answerable": True,
            }
        ]
    else:
        picked = _load_sample_queries(settings, limit=2)
        for p in picked:
            p["answerable"] = True
        samples = picked + [
            {
                "category": "hors_corpus (abstention)",
                "question": "Quelle est la recette officielle de la tarte aux pommes servie à la cantine du campus ?",
                "expected_answer": "Abstention attendue : le modèle doit indiquer que l'information n'est pas dans les documents fournis.",
                "source_doc": None,
                "page": None,
                "answerable": False,
            }
        ]

    runs: list[dict] = []
    error: Exception | None = None
    error_tb = ""

    for item in samples:
        q_text = item["question"]
        try:
            retrieved = retrieve_fn(q_text, settings, settings.top_k)
            trace = generate_answer_fn(q_text, retrieved, settings)
        except Exception as exc:
            error = exc
            error_tb = traceback.format_exc()
            break

        retrieved_pairs = {(rc.chunk.source, rc.chunk.page) for rc in trace.retrieved_chunks}
        citations = _extract_citations(trace.answer)
        for c in citations:
            c["grounded"] = (c["source"], c["page"]) in retrieved_pairs

        runs.append(
            {
                "category": item.get("category", "autre"),
                "question": q_text,
                "answerable": item.get("answerable", True),
                "expected_answer": item.get("expected_answer"),
                "expected_doc": item.get("source_doc"),
                "expected_page": item.get("page"),
                "answer": trace.answer,
                "system_prompt": trace.system_prompt,
                "latency_ms": round(float(trace.latency_ms), 1),
                "prompt_tokens": trace.prompt_tokens,
                "output_tokens": trace.output_tokens,
                "citations": citations,
                "chunks": [
                    {
                        "chunk_id": rc.chunk.chunk_id,
                        "source": rc.chunk.source,
                        "page": rc.chunk.page,
                        "score": round(float(rc.score), 4),
                        "text": rc.chunk.text,
                    }
                    for rc in trace.retrieved_chunks
                ],
            }
        )

    trace_files = sorted(settings.traces_dir.glob("*.json")) if settings.traces_dir.exists() else []
    checks = _run_step5_checks(format_ok, format_detail, runs, len(trace_files), error)

    avg_latency = round(sum(r["latency_ms"] for r in runs) / len(runs), 1) if runs else 0.0
    total_prompt_toks = sum(r["prompt_tokens"] or 0 for r in runs)
    total_output_toks = sum(r["output_tokens"] or 0 for r in runs)
    total_citations = sum(len(r["citations"]) for r in runs)
    grounded_citations = sum(1 for r in runs for c in r["citations"] if c["grounded"])

    payload = {
        "status": "ok" if error is None else ("todo" if isinstance(error, NotImplementedError) else "error"),
        "error_message": str(error) if error else "",
        "error_traceback": error_tb,
        "checks": checks,
        "stats": {
            "runs_count": len(runs),
            "model": settings.generation_model,
            "avg_latency_ms": avg_latency,
            "total_prompt_tokens": total_prompt_toks,
            "total_output_tokens": total_output_toks,
            "citations_summary": f"{grounded_citations}/{total_citations}" if total_citations else "0",
            "traces_count": len(trace_files),
        },
        "runs": runs,
    }

    html_content = _build_step5_html(payload)
    out_path = REPORTS_DIR / "step5_generate.html"
    out_path.write_text(html_content, encoding="utf-8")

    passed = sum(1 for c in checks if c["ok"])
    print(f"Vérifications Étape 5 : {passed}/{len(checks)} réussies.")
    print(f"Rapport interactif généré : {out_path}")

    if open_browser:
        open_in_browser(out_path)

    return out_path


def _build_step5_html(payload: dict) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Étape 5 : Génération ancrée & Citations</title>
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
    main {{ padding: 20px 24px; max-width: 1600px; margin: 0 auto; display: grid; gap: 18px; }}
    .grid-checks {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
    .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }}
    .check-title {{ font-weight: 600; font-size: 0.9rem; display: flex; align-items: center; gap: 8px; }}
    .check-detail {{ color: var(--muted); font-size: 0.83rem; margin-top: 4px; }}
    .error-box {{
      background: rgba(239,68,68,.1); border: 1px solid rgba(239,68,68,.4); border-radius: 10px;
      padding: 14px 16px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.84rem;
      white-space: pre-wrap; overflow-x: auto;
    }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }}
    .kpi {{ background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }}
    .kpi .val {{ font-size: 1.15rem; font-weight: 700; color: var(--accent); }}
    .kpi .lbl {{ font-size: 0.78rem; color: var(--muted); }}
    .workspace {{ display: grid; grid-template-columns: 360px 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 960px) {{ .workspace {{ grid-template-columns: 1fr; }} }}
    .pane {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
    .pane-header {{
      padding: 10px 14px; border-bottom: 1px solid var(--border); background: #162033;
      display: flex; justify-content: space-between; align-items: center; font-size: 0.88rem; font-weight: 600;
    }}
    .pane-body {{ padding: 14px; background: var(--panel-2); max-height: 78vh; overflow: auto; }}
    .q-item {{
      width: 100%; text-align: left; background: var(--panel); color: var(--text);
      border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; margin-bottom: 8px;
      cursor: pointer; display: block;
    }}
    .q-item:hover {{ border-color: var(--accent); }}
    .q-item.active {{ border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }}
    .q-meta {{ display: flex; justify-content: space-between; font-size: 0.76rem; color: var(--muted); margin-bottom: 5px; }}
    .answer-box {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      padding: 14px 16px; margin-bottom: 14px; white-space: pre-wrap; line-height: 1.6;
    }}
    .cite-ok {{
      background: rgba(34,197,94,.2); color: #86efac; border: 1px solid rgba(34,197,94,.45);
      padding: 1px 6px; border-radius: 4px; font-family: monospace; font-size: 0.84em;
    }}
    .cite-bad {{
      background: rgba(239,68,68,.2); color: #fca5a5; border: 1px solid rgba(239,68,68,.45);
      padding: 1px 6px; border-radius: 4px; font-family: monospace; font-size: 0.84em;
    }}
    .truth-box {{
      background: rgba(56,189,248,.08); border: 1px solid rgba(56,189,248,.35);
      border-radius: 8px; padding: 12px 14px; margin-bottom: 14px; font-size: 0.86rem;
    }}
    details {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
      margin-bottom: 10px; overflow: hidden;
    }}
    summary {{
      padding: 9px 12px; cursor: pointer; font-weight: 600; font-size: 0.85rem; background: #172338;
    }}
    .det-body {{ padding: 10px 12px; }}
    pre.code {{
      margin: 0; white-space: pre-wrap; word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.8rem; line-height: 1.5;
    }}
    .chunk-mini {{
      background: var(--panel-2); border: 1px solid var(--border); border-radius: 6px;
      padding: 8px 10px; margin-bottom: 8px;
    }}
    .empty-note {{ color: var(--warn); font-size: 0.9rem; padding: 14px; border: 1px dashed rgba(245,158,11,.5); border-radius: 8px; }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Étape 5 — Inspection de la Génération ancrée & des Citations</h1>
      <div class="sub">Vérifie les réponses Gemini face au Golden Dataset, la validité de chaque citation <code>[fichier, p. X]</code> et l'abstention hors-corpus</div>
    </div>
    <div id="status-badge"></div>
  </header>

  <main>
    <section class="grid-checks" id="checks"></section>
    <section id="error-container"></section>

    <section class="card">
      <div class="kpi-grid" id="kpis"></div>
    </section>

    <section class="workspace">
      <div class="pane">
        <div class="pane-header">
          <span>Questions exécutées</span>
          <span style="color:var(--muted); font-weight:400;" id="q-count"></span>
        </div>
        <div class="pane-body" id="q-list"></div>
      </div>

      <div class="pane">
        <div class="pane-header">
          <span>Réponse générée & Diagnostic</span>
          <span style="color:var(--muted); font-weight:400;" id="run-meta"></span>
        </div>
        <div class="pane-body" id="run-detail"></div>
      </div>
    </section>
  </main>

  <script>
    const DATA = {data_json};
    let selectedIdx = 0;

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function highlightCitations(answer, citations) {{
      let html = escapeHtml(answer);
      const map = new Map();
      for (const c of citations) map.set(c.raw, c.grounded);
      for (const [raw, grounded] of map.entries()) {{
        const escRaw = escapeHtml(raw);
        const cls = grounded ? "cite-ok" : "cite-bad";
        const tip = grounded ? "Citation présente dans les chunks récupérés" : "Attention : source/page absente des chunks récupérés";
        html = html.split(escRaw).join(`<span class="${{cls}}" title="${{tip}}">${{escRaw}}</span>`);
      }}
      return html;
    }}

    function renderHeader() {{
      const badge = document.getElementById("status-badge");
      if (DATA.status === "ok") badge.innerHTML = '<span class="badge ok">✅ Génération exécutée</span>';
      else if (DATA.status === "todo") badge.innerHTML = '<span class="badge todo">🛠️ TODO à coder dans generate.py</span>';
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
        ["Modèle", s.model],
        ["Questions exécutées", s.runs_count],
        ["Latence moyenne", `${{s.avg_latency_ms}} ms`],
        ["Tokens entrée / sortie", `${{s.total_prompt_tokens}} / ${{s.total_output_tokens}}`],
        ["Citations ancrées", s.citations_summary],
        ["Traces JSON", s.traces_count],
      ].map(([lbl, val]) => `<div class="kpi"><div class="val">${{escapeHtml(val)}}</div><div class="lbl">${{lbl}}</div></div>`).join("");
    }}

    function renderList() {{
      const listEl = document.getElementById("q-list");
      document.getElementById("q-count").textContent = `${{DATA.runs.length}} exécution(s)`;
      if (!DATA.runs.length) {{
        listEl.innerHTML = '<div class="empty-note">Implémente <code>format_context()</code> et <code>generate_answer()</code> dans <code>src/rag_sc26/generate.py</code> puis relance.</div>';
        return;
      }}
      listEl.innerHTML = DATA.runs.map((r, idx) => {{
        const cCount = r.citations.length;
        const badge = r.answerable ? `📎 ${{cCount}} citation(s)` : "🛡️ Test abstention";
        return `
          <button class="q-item ${{idx === selectedIdx ? 'active' : ''}}" data-idx="${{idx}}">
            <div class="q-meta">
              <span>${{escapeHtml(r.category)}} · ${{r.latency_ms}} ms</span>
              <strong>${{badge}}</strong>
            </div>
            <div style="font-size:0.86rem;">${{escapeHtml(r.question)}}</div>
          </button>
        `;
      }}).join("");

      listEl.querySelectorAll(".q-item").forEach(btn => {{
        btn.addEventListener("click", () => {{
          selectedIdx = Number(btn.dataset.idx);
          renderList();
          renderDetail();
        }});
      }});
    }}

    function renderDetail() {{
      const el = document.getElementById("run-detail");
      const r = DATA.runs[selectedIdx];
      if (!r) {{
        document.getElementById("run-meta").textContent = "";
        el.innerHTML = '<div class="empty-note">Aucune réponse générée à afficher pour le moment.</div>';
        return;
      }}

      document.getElementById("run-meta").textContent = `${{r.latency_ms}} ms · in=${{r.prompt_tokens ?? "?"}} / out=${{r.output_tokens ?? "?"}} tokens`;

      let html = `
        <div style="font-size:0.84rem; font-weight:600; margin-bottom:6px;">Réponse générée (vert = citation vérifiée dans les chunks, rouge = citation non trouvée) :</div>
        <div class="answer-box">${{highlightCitations(r.answer, r.citations)}}</div>
      `;

      if (r.expected_answer) {{
        html += `
          <div class="truth-box">
            <strong>${{r.answerable ? "Réponse attendue (Golden Dataset)" : "Comportement attendu (Hors-corpus)"}} :</strong>
            ${{r.expected_doc ? `<span style="margin-left:8px; color:var(--muted);"><code>${{escapeHtml(r.expected_doc)}}</code>, p. ${{r.expected_page}}</span>` : ""}}
            <div style="margin-top:6px;">${{escapeHtml(r.expected_answer)}}</div>
          </div>
        `;
      }}

      html += `
        <details open>
          <summary>Chunks envoyés au LLM (${{r.chunks.length}})</summary>
          <div class="det-body">
            ${{r.chunks.map((ch, i) => `
              <div class="chunk-mini">
                <div style="font-size:0.8rem; color:var(--accent); margin-bottom:4px;">
                  <strong>#${{i + 1}}</strong> · <code>${{escapeHtml(ch.source)}}</code> (p. ${{ch.page}}) · score=${{ch.score}}
                </div>
                <pre class="code">${{escapeHtml(ch.text)}}</pre>
              </div>
            `).join("")}}
          </div>
        </details>
        <details>
          <summary>Prompt système utilisé</summary>
          <div class="det-body"><pre class="code">${{escapeHtml(r.system_prompt)}}</pre></div>
        </details>
      `;

      el.innerHTML = html;
    }}

    renderHeader();
    renderList();
    renderDetail();
  </script>
</body>
</html>
"""
