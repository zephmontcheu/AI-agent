"""Visualiseur conceptuel pour l'ingestion structurée (v1).

Montre comment un parseur PDF structuré (`pymupdf4llm`) passe d'une page visuelle
à du Markdown exploitable par un RAG, sans entrer dans les détails d'implémentation.

Usage :
    uv run python -m rag_sc26.v1.visualize_concept
    uv run python -m rag_sc26.v1.visualize_concept --no-open
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pymupdf
import pymupdf4llm

from rag_sc26.config import Settings
from rag_sc26.v0.ingest import detect_printed_page_offset
from rag_sc26.visualize import REPORTS_DIR, open_in_browser


def _extract_page_geometry(page: pymupdf.Page) -> dict:
    """Extrait les zones visuelles d'une page PDF (titres, paragraphes, tableaux)."""
    rect = page.rect
    width = float(rect.width) or 1.0
    height = float(rect.height) or 1.0

    # 1. Tableaux détectés géométriquement par PyMuPDF (même moteur que pymupdf4llm)
    tables_boxes: list[dict] = []
    try:
        found = page.find_tables()
        for tbl in found.tables:
            x0, y0, x1, y1 = tbl.bbox
            tables_boxes.append(
                {
                    "kind": "table",
                    "x": round(x0 / width * 100, 2),
                    "y": round(y0 / height * 100, 2),
                    "w": round((x1 - x0) / width * 100, 2),
                    "h": round((y1 - y0) / height * 100, 2),
                    "rows": len(tbl.extract()),
                    "cols": len(tbl.extract()[0]) if tbl.extract() else 0,
                }
            )
    except Exception:
        pass

    # 2. Blocs de texte avec taille de police dominante pour distinguer titres vs paragraphes
    text_dict = page.get_text("dict")
    all_sizes: list[float] = []
    raw_blocks: list[tuple[tuple[float, float, float, float], float, str]] = []

    for blk in text_dict.get("blocks", []):
        if blk.get("type") != 0:
            continue
        sizes: list[float] = []
        snippets: list[str] = []
        for line in blk.get("lines", []):
            for span in line.get("spans", []):
                txt = (span.get("text") or "").strip()
                if txt:
                    sizes.append(float(span.get("size", 10.0)))
                    snippets.append(txt)
        if not sizes:
            continue
        all_sizes.extend(sizes)
        raw_blocks.append((blk["bbox"], max(sizes), " ".join(snippets)[:80]))

    body_size = statistics.median(all_sizes) if all_sizes else 10.0

    def _inside_table(bbox: tuple[float, float, float, float]) -> bool:
        bx0, by0, bx1, by1 = bbox
        cx = (bx0 + bx1) / 2 / width * 100
        cy = (by0 + by1) / 2 / height * 100
        for tb in tables_boxes:
            if tb["x"] <= cx <= tb["x"] + tb["w"] and tb["y"] <= cy <= tb["y"] + tb["h"]:
                return True
        return False

    heading_boxes: list[dict] = []
    body_boxes: list[dict] = []
    for bbox, max_size, snippet in raw_blocks:
        if _inside_table(bbox):
            continue
        x0, y0, x1, y1 = bbox
        box = {
            "x": round(x0 / width * 100, 2),
            "y": round(y0 / height * 100, 2),
            "w": round((x1 - x0) / width * 100, 2),
            "h": round((y1 - y0) / height * 100, 2),
            "size": round(max_size, 1),
            "snippet": snippet,
        }
        if max_size >= body_size * 1.18:
            box["kind"] = "heading"
            heading_boxes.append(box)
        else:
            box["kind"] = "paragraph"
            body_boxes.append(box)

    return {
        "body_font_size": round(body_size, 1),
        "tables": tables_boxes,
        "headings": heading_boxes,
        "paragraphs": body_boxes,
    }


def _ensure_page_png(pdf_path: Path, physical_idx: int, dpi: int = 125) -> str:
    """Rend une page PDF en PNG dans reports/pages/<stem>/ si absente."""
    stem = pdf_path.stem
    out_dir = REPORTS_DIR / "pages" / stem
    out_dir.mkdir(parents=True, exist_ok=True)
    img_name = f"p{physical_idx + 1:03d}.png"
    img_path = out_dir / img_name
    if not img_path.exists():
        with pymupdf.open(pdf_path) as doc:
            pix = doc[physical_idx].get_pixmap(dpi=dpi)
            pix.save(img_path)
    return f"pages/{stem}/{img_name}"


def _pick_interesting_pages(pdfs_dir: Path, max_pages: int = 6) -> list[dict]:
    """Sélectionne des pages réelles contenant des tableaux et des titres pour la démo."""
    candidates: list[dict] = []
    preferred = [
        ("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 13),
        ("DOCUMENTATION-CLUSTERCOCKPIT.pdf", 8),
        ("DOCUMENTATION-HPC-WORKSPACE.pdf", 9),
        ("DOCUMENTATION_LLAMA2_BENCHMARK_HELMA.pdf", 41),
    ]

    seen: set[tuple[str, int]] = set()
    for pdf_name, printed_page in preferred:
        pdf_path = pdfs_dir / pdf_name
        if not pdf_path.exists():
            continue
        with pymupdf.open(pdf_path) as doc:
            offset = detect_printed_page_offset(doc)
            phys = printed_page - offset - 1
            if not (0 <= phys < len(doc)):
                continue
            page = doc[phys]
            v0_text = page.get_text("text").strip()
            md_list = pymupdf4llm.to_markdown(doc, pages=[phys], page_chunks=True)
            v1_text = (md_list[0].get("text") or "").strip() if md_list else ""
            geom = _extract_page_geometry(page)
            img_rel = _ensure_page_png(pdf_path, phys)
            candidates.append(
                {
                    "source": pdf_name,
                    "page": printed_page,
                    "img": img_rel,
                    "v0_text": v0_text,
                    "v1_text": v1_text,
                    "geometry": geom,
                }
            )
            seen.add((pdf_name, printed_page))

    # Complète si besoin avec d'autres pages contenant un tableau
    if len(candidates) < max_pages:
        for pdf_path in sorted(pdfs_dir.glob("*.pdf")):
            if len(candidates) >= max_pages:
                break
            with pymupdf.open(pdf_path) as doc:
                offset = detect_printed_page_offset(doc)
                for phys in range(min(len(doc), 25)):
                    printed = phys + 1 + offset
                    if (pdf_path.name, printed) in seen:
                        continue
                    page = doc[phys]
                    try:
                        has_tbl = len(page.find_tables().tables) > 0
                    except Exception:
                        has_tbl = False
                    if not has_tbl:
                        continue
                    v0_text = page.get_text("text").strip()
                    md_list = pymupdf4llm.to_markdown(doc, pages=[phys], page_chunks=True)
                    v1_text = (md_list[0].get("text") or "").strip() if md_list else ""
                    geom = _extract_page_geometry(page)
                    img_rel = _ensure_page_png(pdf_path, phys)
                    candidates.append(
                        {
                            "source": pdf_path.name,
                            "page": printed,
                            "img": img_rel,
                            "v0_text": v0_text,
                            "v1_text": v1_text,
                            "geometry": geom,
                        }
                    )
                    seen.add((pdf_path.name, printed))
                    if len(candidates) >= max_pages:
                        break

    return candidates


def _build_html(pages: list[dict]) -> str:
    data_json = json.dumps(pages, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Comprendre l'ingestion structurée (v1)</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131a2e;
    --card: #1a2340;
    --border: #2a3558;
    --text: #e6ecff;
    --muted: #93a3c7;
    --blue: #38bdf8;
    --green: #22c55e;
    --amber: #f59e0b;
    --slate: #94a3b8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 24px;
    font-family: Inter, system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  .wrap {{ max-width: min(96vw, 1720px); margin: 0 auto; }}
  header {{
    display: flex; justify-content: space-between; align-items: flex-end;
    flex-wrap: wrap; gap: 16px;
    padding-bottom: 16px; border-bottom: 1px solid var(--border);
    margin-bottom: 20px;
  }}
  h1 {{ margin: 0; font-size: 1.45rem; }}
  .sub {{ color: var(--muted); font-size: 0.92rem; margin-top: 4px; }}

  .flow {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 12px; margin-bottom: 20px;
  }}
  .step {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 14px;
  }}
  .step-num {{ font-size: 0.75rem; color: var(--blue); font-weight: 700; text-transform: uppercase; }}
  .step h3 {{ margin: 4px 0 6px; font-size: 0.96rem; }}
  .step p {{ margin: 0; font-size: 0.84rem; color: var(--muted); }}

  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 12px 16px; margin-bottom: 18px;
  }}
  select {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 7px 12px; font-size: 0.88rem;
  }}
  .toggle-btn {{
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    border-radius: 8px; padding: 7px 12px; font-size: 0.84rem; cursor: pointer;
  }}
  .toggle-btn.active-blue {{ background: rgba(56,189,248,0.18); color: #7dd3fc; border-color: var(--blue); }}
  .toggle-btn.active-green {{ background: rgba(34,197,94,0.18); color: #86efac; border-color: var(--green); }}
  .toggle-btn.active-slate {{ background: rgba(148,163,184,0.18); color: #cbd5e1; border-color: var(--slate); }}

  .main-grid {{
    display: grid; grid-template-columns: minmax(360px, 1fr) minmax(420px, 1.25fr);
    gap: 18px; align-items: start;
  }}
  @media (max-width: 1020px) {{
    .main-grid {{ grid-template-columns: 1fr; }}
  }}
  .panel {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 12px; padding: 16px;
  }}
  .panel-head {{
    display: flex; justify-content: space-between; align-items: center;
    gap: 10px; margin-bottom: 12px; flex-wrap: wrap;
  }}
  .panel-head h2 {{ margin: 0; font-size: 1.05rem; }}

  .page-stage {{
    position: relative; width: 100%; border-radius: 8px; overflow: hidden;
    background: #fff; border: 1px solid var(--border);
  }}
  .page-stage img {{ display: block; width: 100%; height: auto; }}
  .overlay {{ position: absolute; inset: 0; pointer-events: none; }}
  .box {{
    position: absolute; border-radius: 3px;
    transition: opacity 0.2s;
  }}
  .box.heading {{ border: 2px solid var(--blue); background: rgba(56,189,248,0.16); }}
  .box.table {{ border: 2.5px solid var(--green); background: rgba(34,197,94,0.18); }}
  .box.paragraph {{ border: 1px dashed rgba(148,163,184,0.65); background: rgba(148,163,184,0.08); }}
  .box-tag {{
    position: absolute; top: -18px; left: 0;
    font-size: 0.68rem; font-weight: 700; padding: 1px 5px; border-radius: 3px;
    white-space: nowrap;
  }}
  .box.heading .box-tag {{ background: var(--blue); color: #082f49; }}
  .box.table .box-tag {{ background: var(--green); color: #052e16; }}

  .tabs {{ display: flex; gap: 8px; margin-bottom: 12px; }}
  .tab {{
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    border-radius: 8px; padding: 7px 14px; font-size: 0.85rem; cursor: pointer;
  }}
  .tab.active {{
    background: rgba(56,189,248,0.18); color: #e0f2fe; border-color: var(--blue); font-weight: 600;
  }}

  .compare-split {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 12px;
  }}
  @media (max-width: 1350px) {{
    .compare-split {{ grid-template-columns: 1fr; }}
  }}
  .code-box {{
    background: #0a0f1d; border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; max-height: 640px; overflow: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 0.78rem; white-space: pre-wrap; word-break: break-word;
  }}
  .col-label {{
    font-size: 0.8rem; font-weight: 600; margin-bottom: 6px;
    display: flex; justify-content: space-between; color: var(--muted);
  }}
  .md-hl-head {{ color: #7dd3fc; font-weight: 700; }}
  .md-hl-tbl {{ color: #86efac; }}
  .stats-line {{ font-size: 0.82rem; color: var(--muted); }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Comment fonctionne l'ingestion structurée (v1)</h1>
      <div class="sub">Observer comment la géométrie d'une page PDF devient du Markdown lisible par le RAG</div>
    </div>
    <div class="stats-line" id="page-stats"></div>
  </header>

  <div class="flow">
    <div class="step">
      <div class="step-num">1. Page PDF brute</div>
      <h3>Des coordonnées, pas du texte structuré</h3>
      <p>Un PDF place des morceaux de texte et des traits à des positions (x, y). Il ne stocke ni balise de titre ni structure de tableau.</p>
    </div>
    <div class="step">
      <div class="step-num">2. Détection géométrique</div>
      <h3>Repérer titres et grilles</h3>
      <p>Le parseur compare les tailles de police pour repérer les titres, et détecte les alignements de lignes et de cellules pour reconstruire les tableaux.</p>
    </div>
    <div class="step">
      <div class="step-num">3. Traduction Markdown</div>
      <h3>Encoder la structure dans le texte</h3>
      <p>Les titres deviennent <code>#</code> ou <code>##</code> et les tableaux deviennent des grilles <code>| col | col |</code>. Le sens spatial reste présent après découpage.</p>
    </div>
    <div class="step">
      <div class="step-num">4. Effet sur le RAG</div>
      <h3>Meilleurs chunks, meilleures réponses</h3>
      <p>Quand un chunk contient une ligne de tableau en Markdown, les embeddings et le LLM relient chaque valeur à sa colonne au lieu de lire une liste plate.</p>
    </div>
  </div>

  <div class="toolbar">
    <label for="page-select" style="font-size:0.85rem; color:var(--muted);">Page observée :</label>
    <select id="page-select"></select>
    <span style="flex:1;"></span>
    <button class="toggle-btn active-blue" id="btn-headings">Titres détectés</button>
    <button class="toggle-btn active-green" id="btn-tables">Tableaux détectés</button>
    <button class="toggle-btn" id="btn-paragraphs">Paragraphes</button>
  </div>

  <div class="main-grid">
    <div class="panel">
      <div class="panel-head">
        <h2>Vue géométrique du PDF</h2>
        <span class="stats-line" id="geom-summary"></span>
      </div>
      <div class="page-stage">
        <img id="pdf-img" alt="Page PDF" />
        <div class="overlay" id="overlay"></div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2>Texte extrait : v0 brut vs v1 Markdown</h2>
        <div class="tabs">
          <button class="tab active" data-mode="split">Côte à côte</button>
          <button class="tab" data-mode="v0">v0 seul</button>
          <button class="tab" data-mode="v1">v1 seul</button>
        </div>
      </div>
      <div id="text-view"></div>
    </div>
  </div>
</div>

<script>
const PAGES = {data_json};
let currentIdx = 0;
let showHeadings = true;
let showTables = true;
let showParagraphs = false;
let viewMode = "split";

const selectEl = document.getElementById("page-select");
PAGES.forEach((p, idx) => {{
  const opt = document.createElement("option");
  opt.value = idx;
  const nT = p.geometry.tables.length;
  const nH = p.geometry.headings.length;
  opt.textContent = `${{p.source}} — p. ${{p.page}} (${{nT}} tableau(x), ${{nH}} titre(s))`;
  selectEl.appendChild(opt);
}});

function esc(s) {{
  return String(s).replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
}}

function highlightMarkdown(text) {{
  return esc(text).split("\\n").map(line => {{
    if (/^\\s*#{{1,6}}\\s+/.test(line)) return `<span class="md-hl-head">${{line}}</span>`;
    if (/^\\s*\\|/.test(line)) return `<span class="md-hl-tbl">${{line}}</span>`;
    return line;
  }}).join("\\n");
}}

function render() {{
  const p = PAGES[currentIdx];
  if (!p) return;

  document.getElementById("pdf-img").src = p.img;
  const g = p.geometry;
  document.getElementById("page-stats").textContent =
    `Police du corps ≈ ${{g.body_font_size}} pt · v0: ${{p.v0_text.length}} car. · v1: ${{p.v1_text.length}} car.`;
  document.getElementById("geom-summary").textContent =
    `${{g.headings.length}} titre(s) · ${{g.tables.length}} tableau(x) · ${{g.paragraphs.length}} paragraphe(s)`;

  const boxes = [];
  if (showParagraphs) {{
    g.paragraphs.forEach(b => {{
      boxes.push(`<div class="box paragraph" style="left:${{b.x}}%;top:${{b.y}}%;width:${{b.w}}%;height:${{b.h}}%;"></div>`);
    }});
  }}
  if (showHeadings) {{
    g.headings.forEach(b => {{
      boxes.push(`<div class="box heading" style="left:${{b.x}}%;top:${{b.y}}%;width:${{b.w}}%;height:${{b.h}}%;"><span class="box-tag">Titre (${{b.size}}pt)</span></div>`);
    }});
  }}
  if (showTables) {{
    g.tables.forEach(b => {{
      boxes.push(`<div class="box table" style="left:${{b.x}}%;top:${{b.y}}%;width:${{b.w}}%;height:${{b.h}}%;"><span class="box-tag">Tableau ${{b.rows}}×${{b.cols}}</span></div>`);
    }});
  }}
  document.getElementById("overlay").innerHTML = boxes.join("");

  const v0Block = `
    <div>
      <div class="col-label"><span>v0 : PyMuPDF brut (texte aplati)</span><span>${{p.v0_text.length}} car.</span></div>
      <div class="code-box">${{esc(p.v0_text)}}</div>
    </div>`;
  const v1Block = `
    <div>
      <div class="col-label"><span>v1 : pymupdf4llm (Markdown structuré)</span><span>${{p.v1_text.length}} car.</span></div>
      <div class="code-box">${{highlightMarkdown(p.v1_text)}}</div>
    </div>`;

  const container = document.getElementById("text-view");
  if (viewMode === "split") {{
    container.innerHTML = `<div class="compare-split">${{v0Block}}${{v1Block}}</div>`;
  }} else if (viewMode === "v0") {{
    container.innerHTML = v0Block;
  }} else {{
    container.innerHTML = v1Block;
  }}
}}

selectEl.addEventListener("change", () => {{ currentIdx = Number(selectEl.value); render(); }});

document.getElementById("btn-headings").addEventListener("click", (e) => {{
  showHeadings = !showHeadings;
  e.target.classList.toggle("active-blue", showHeadings);
  render();
}});
document.getElementById("btn-tables").addEventListener("click", (e) => {{
  showTables = !showTables;
  e.target.classList.toggle("active-green", showTables);
  render();
}});
document.getElementById("btn-paragraphs").addEventListener("click", (e) => {{
  showParagraphs = !showParagraphs;
  e.target.classList.toggle("active-slate", showParagraphs);
  render();
}});

document.querySelectorAll(".tab").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    viewMode = btn.dataset.mode;
    render();
  }});
}});

render();
</script>
</body>
</html>
"""


def visualize_v1_concept(settings: Settings | None = None, open_browser: bool = True) -> Path:
    """Génère reports/v1_ingest_concept.html et l'ouvre dans le navigateur."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pages = _pick_interesting_pages(settings.pdfs_dir)
    out_path = REPORTS_DIR / "v1_ingest_concept.html"
    out_path.write_text(_build_html(pages), encoding="utf-8")
    print(f"Visualiseur conceptuel v1 généré : {out_path} ({len(pages)} pages analysées)")
    if open_browser:
        open_in_browser(out_path)
    return out_path


if __name__ == "__main__":
    visualize_v1_concept(open_browser="--no-open" not in sys.argv)
