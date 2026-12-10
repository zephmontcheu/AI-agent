"""Visualiseur interactif page par page pour les 4 fonctions de `v2/chunking.py`.

Permet de parcourir toutes les vraies pages Markdown du corpus SC26 (sélection du PDF,
boutons Précédente / Suivante, filtres multi-chunks et blocs hors-taille) et d'observer
sur chaque page ce que produit chacune des 4 fonctions :
1. `_split_page_into_sections`
2. `_split_section_paragraphs`
3. `_split_oversized_block`
4. `chunk_pages_contextual` (résultat final)

Usage :
    uv run python -m rag_sc26.v2.chunking
    uv run python -m rag_sc26.v2.visualize_concept --no-open
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from rag_sc26.config import Settings
from rag_sc26.models import DocumentPage
from rag_sc26.v1.ingest import load_pdfs_markdown
from rag_sc26.visualize import REPORTS_DIR, open_in_browser


def _pdfs_signature(pdfs_dir: Path) -> list[dict]:
    return [
        {"name": p.name, "size": p.stat().st_size, "mtime": int(p.stat().st_mtime)}
        for p in sorted(pdfs_dir.glob("*.pdf"))
    ]


def _load_v1_pages_cached(pdfs_dir: Path) -> list[DocumentPage]:
    """Charge les pages Markdown v1 depuis le cache, `ab_v1_parsing.html`, ou `load_pdfs_markdown`."""
    cache_path = REPORTS_DIR / ".cache_v1_pages.json"
    sig = _pdfs_signature(pdfs_dir)

    if cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("signature") == sig:
                return [DocumentPage.model_validate(item) for item in cached["pages"]]
        except Exception:
            pass

    # Réutilise les pages déjà parsées dans reports/ab_v1_parsing.html si présentes
    ab_v1_path = REPORTS_DIR / "ab_v1_parsing.html"
    pages: list[DocumentPage] = []
    if ab_v1_path.exists():
        try:
            html = ab_v1_path.read_text(encoding="utf-8")
            m = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
            if m:
                data = json.loads(m.group(1))
                for pdf in data.get("pdfs", []):
                    src = pdf["name"]
                    for pg in pdf.get("pages", []):
                        txt = (pg.get("v1_text") or "").strip()
                        if txt:
                            pages.append(DocumentPage(source=src, page=int(pg["page"]), text=txt))
        except Exception:
            pages = []

    if not pages:
        pages = load_pdfs_markdown(pdfs_dir)

    cache_path.write_text(
        json.dumps(
            {"signature": sig, "pages": [p.model_dump() for p in pages]},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return pages


def _build_html(pages_by_pdf: dict[str, list[dict]], max_chars: int, overlap: int) -> str:
    payload = {
        "max_chars": max_chars,
        "overlap": overlap,
        "pdfs": [
            {"name": name, "pages": items}
            for name, items in pages_by_pdf.items()
        ],
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>RAG SC26 — Chunking v2 (page par page et par fonction)</title>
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
    --purple: #a78bfa;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 20px 24px;
    font-family: Inter, system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  .wrap {{ max-width: min(97vw, 1780px); margin: 0 auto; }}
  header {{
    display: flex; justify-content: space-between; align-items: flex-end;
    flex-wrap: wrap; gap: 14px;
    padding-bottom: 14px; border-bottom: 1px solid var(--border);
    margin-bottom: 16px;
  }}
  h1 {{ margin: 0; font-size: 1.38rem; }}
  .sub {{ color: var(--muted); font-size: 0.88rem; margin-top: 3px; }}

  .top-stats {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px; margin-bottom: 14px;
  }}
  .stat-box {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 14px;
  }}
  .stat-val {{ font-size: 1.25rem; font-weight: 700; color: var(--blue); }}
  .stat-lbl {{ font-size: 0.75rem; color: var(--muted); }}

  .toolbar {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 14px; margin-bottom: 12px;
    font-size: 0.85rem;
  }}
  select, button, input[type="text"] {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 6px 11px; font-size: 0.84rem;
  }}
  button {{ cursor: pointer; }}
  button:hover:not(:disabled) {{ border-color: var(--blue); }}
  button:disabled {{ opacity: 0.4; cursor: not-allowed; }}
  label.chk {{ display: inline-flex; align-items: center; gap: 6px; color: var(--muted); cursor: pointer; }}

  .sliders {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 18px;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 9px 14px; margin-bottom: 14px;
    font-size: 0.84rem; color: var(--muted);
  }}
  .sliders label {{ display: inline-flex; align-items: center; gap: 8px; }}
  .sliders strong {{ color: var(--text); font-family: monospace; }}

  .fn-tabs {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px; margin-bottom: 14px;
  }}
  .fn-tab {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; text-align: left;
    color: var(--text); cursor: pointer;
  }}
  .fn-tab:hover {{ border-color: var(--blue); }}
  .fn-tab.active {{
    background: #182342; border-color: var(--blue);
    box-shadow: 0 0 0 1px var(--blue);
  }}
  .fn-tab .name {{ font-family: ui-monospace, Menlo, monospace; font-size: 0.82rem; color: var(--blue); font-weight: 700; }}
  .fn-tab .meta {{ font-size: 0.76rem; color: var(--muted); margin-top: 3px; }}

  .split {{
    display: grid; grid-template-columns: minmax(360px, 0.95fr) minmax(420px, 1.15fr);
    gap: 16px; align-items: start;
  }}
  @media (max-width: 1080px) {{
    .split {{ grid-template-columns: 1fr; }}
  }}
  .panel {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 12px; padding: 14px 16px; min-width: 0;
  }}
  .panel-head {{
    display: flex; justify-content: space-between; align-items: center;
    gap: 8px; flex-wrap: wrap; margin-bottom: 10px;
  }}
  .panel-head h2 {{ margin: 0; font-size: 1rem; }}

  .state-bar {{
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    font-size: 0.8rem; color: var(--muted); margin-bottom: 10px;
    background: rgba(0,0,0,0.22); padding: 7px 10px; border-radius: 8px;
  }}
  .pill {{
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-family: monospace; font-size: 0.74rem; font-weight: 600;
  }}
  .pill.blue {{ background: rgba(56,189,248,0.18); color: #7dd3fc; }}
  .pill.green {{ background: rgba(34,197,94,0.18); color: #86efac; }}
  .pill.amber {{ background: rgba(245,158,11,0.2); color: #fcd34d; }}
  .pill.purple {{ background: rgba(167,139,250,0.2); color: #ddd6fe; }}

  .pre-box {{
    background: #0a0f1d; border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; max-height: 680px; overflow: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 0.78rem; white-space: pre-wrap; word-break: break-word;
  }}
  .item-card {{
    background: var(--card); border: 1px solid var(--border);
    border-radius: 9px; padding: 11px 12px; margin-bottom: 10px;
  }}
  .item-card.over {{ border-color: rgba(245,158,11,0.65); }}
  .item-head {{
    display: flex; justify-content: space-between; align-items: center;
    gap: 8px; flex-wrap: wrap; margin-bottom: 7px; font-size: 0.8rem;
  }}
  .prefix-banner {{
    background: rgba(34,197,94,0.14); border: 1px solid rgba(34,197,94,0.4);
    color: #86efac; padding: 5px 9px; border-radius: 6px;
    font-family: monospace; font-size: 0.76rem; margin-bottom: 8px;
    overflow-wrap: anywhere;
  }}
  .hl-head {{ color: #7dd3fc; font-weight: 700; }}
  .hl-overlap {{ background: rgba(56,189,248,0.22); color: #bae6fd; border-radius: 3px; padding: 0 2px; }}
  .explain {{ font-size: 0.82rem; color: var(--muted); margin: 0 0 12px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Chunking v2 : inspection page par page et par fonction</h1>
      <div class="sub">Fais défiler tes vraies pages Markdown et observe la sortie de chaque fonction jusqu'au résultat final</div>
    </div>
    <div id="page-counter" class="pill blue"></div>
  </header>

  <div class="top-stats" id="top-stats"></div>

  <div class="toolbar">
    <select id="pdf-select"></select>
    <button id="btn-prev">← Précédente</button>
    <select id="page-select"></select>
    <button id="btn-next">Suivante →</button>
    <label class="chk"><input type="checkbox" id="chk-multi" /> Multi-chunks uniquement</label>
    <label class="chk"><input type="checkbox" id="chk-over" /> Blocs hors-taille uniquement</label>
    <span style="flex:1;"></span>
    <input type="text" id="txt-search" placeholder="Filtrer par mot..." style="width:180px;" />
  </div>

  <div class="sliders">
    <label>max_chars :
      <input type="range" id="rng-max" min="400" max="3000" step="100" value="{max_chars}" />
      <strong id="val-max">{max_chars}</strong>
    </label>
    <label>overlap :
      <input type="range" id="rng-ov" min="0" max="600" step="50" value="{overlap}" />
      <strong id="val-ov">{overlap}</strong>
    </label>
    <span>Les 4 fonctions recalculent en direct sur tout le corpus quand tu bouges ces paramètres.</span>
  </div>

  <div class="fn-tabs" id="fn-tabs">
    <button class="fn-tab" data-fn="1">
      <div class="name">1. _split_page_into_sections()</div>
      <div class="meta" id="meta-1"></div>
    </button>
    <button class="fn-tab" data-fn="2">
      <div class="name">2. _split_section_paragraphs()</div>
      <div class="meta" id="meta-2"></div>
    </button>
    <button class="fn-tab" data-fn="3">
      <div class="name">3. _split_oversized_block()</div>
      <div class="meta" id="meta-3"></div>
    </button>
    <button class="fn-tab active" data-fn="4">
      <div class="name">4. chunk_pages_contextual() (final)</div>
      <div class="meta" id="meta-4"></div>
    </button>
  </div>

  <div class="split">
    <div class="panel">
      <div class="panel-head">
        <h2 id="left-title">Page Markdown brute (sortie v1)</h2>
        <span class="pill blue" id="left-chars"></span>
      </div>
      <div class="state-bar" id="section-state"></div>
      <div class="pre-box" id="left-text"></div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2 id="right-title">Résultat</h2>
        <span class="pill green" id="right-badge"></span>
      </div>
      <p class="explain" id="right-explain"></p>
      <div id="right-content" style="max-height:700px; overflow:auto;"></div>
    </div>
  </div>
</div>

<script>
const DATA = {data_json};
let maxChars = DATA.max_chars;
let overlap = DATA.overlap;
let selectedPdfIdx = 0;
let filteredIndices = [];
let cursorPos = 0;
let activeFn = 4;

const headRe = /^#{{1,6}}\\s+(.+)$/;

function esc(s) {{
  return String(s).replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
}}

function hlHeadings(text) {{
  return esc(text).split("\\n").map(ln => headRe.test(ln.trim()) ? `<span class="hl-head">${{ln}}</span>` : ln).join("\\n");
}}

function splitOversized(text, maxC, ov) {{
  const safeOv = Math.min(ov, maxC - 20);
  const step = maxC - safeOv;
  const slices = [];
  for (let start = 0; start < text.length; start += step) {{
    const piece = text.slice(start, start + maxC).trim();
    if (piece) slices.push({{ text: piece, start, end: Math.min(start + maxC, text.length) }});
    if (start + maxC >= text.length) break;
  }}
  return {{ step, safeOv, slices }};
}}

function splitParagraphs(body, maxC, ov) {{
  const paragraphs = body.split("\\n\\n").map(p => p.trim()).filter(Boolean);
  const pieces = [];
  const overs = [];
  let buf = [];
  let bufLen = 0;

  for (const para of paragraphs) {{
    if (para.length > maxC) {{
      if (buf.length) {{
        pieces.push({{ text: buf.join("\\n\\n"), via: "buffer" }});
        buf = []; bufLen = 0;
      }}
      const res = splitOversized(para, maxC, ov);
      overs.push({{ original: para, ...res }});
      res.slices.forEach(sl => pieces.push({{ text: sl.text, via: "sliding" }}));
      continue;
    }}
    const added = buf.length === 0 ? para.length : para.length + 2;
    if (bufLen + added > maxC) {{
      pieces.push({{ text: buf.join("\\n\\n"), via: "buffer" }});
      buf = [para];
      bufLen = para.length;
    }} else {{
      buf.push(para);
      bufLen += added;
    }}
  }}
  if (buf.length) pieces.push({{ text: buf.join("\\n\\n"), via: "buffer" }});
  return {{ paragraphs, pieces, overs }};
}}

function splitSections(page, currentSection) {{
  let active = currentSection[page.source] || "Introduction";
  const secBefore = active;
  const sections = [];
  let linesBuf = [];

  for (const line of page.text.split("\\n")) {{
    const m = line.trim().match(headRe);
    if (m) {{
      const body = linesBuf.join("\\n").trim();
      if (body) sections.push({{ section: active, body }});
      active = m[1].replace(/\\*/g, "").trim() || active;
      currentSection[page.source] = active;
      linesBuf = [line];
    }} else {{
      linesBuf.push(line);
    }}
  }}
  const body = linesBuf.join("\\n").trim();
  if (body) sections.push({{ section: active, body }});
  if (!currentSection[page.source]) currentSection[page.source] = active;
  return {{ secBefore, secAfter: currentSection[page.source], sections }};
}}

let computedPdfs = [];

function recomputeAll() {{
  let totalPages = 0, totalChunks = 0, totalOvers = 0, multiPages = 0, sumChars = 0;
  computedPdfs = DATA.pdfs.map(pdf => {{
    const currentSection = {{}};
    let pdfChunks = 0, pdfMulti = 0, pdfOvers = 0;
    const pages = pdf.pages.map(page => {{
      totalPages += 1;
      const s1 = splitSections(page, currentSection);
      const s2 = [];
      const s3 = [];
      const chunks = [];
      let pageIdx = 0;

      for (const sec of s1.sections) {{
        const r2 = splitParagraphs(sec.body, maxChars, overlap);
        s2.push({{ section: sec.section, ...r2 }});
        r2.overs.forEach(o => s3.push({{ section: sec.section, ...o }}));
        for (const pc of r2.pieces) {{
          const prefix = `[Document: ${{page.source}} | Page: ${{page.page}} | Section: ${{sec.section}}]`;
          const fullLen = prefix.length + 2 + pc.text.length;
          sumChars += fullLen;
          chunks.push({{
            chunk_id: `${{page.source}}::p${{page.page}}::c${{pageIdx}}`,
            section: sec.section,
            via: pc.via,
            prefix,
            body: pc.text,
            chars: fullLen,
          }});
          pageIdx += 1;
        }}
      }}
      pdfChunks += chunks.length;
      totalChunks += chunks.length;
      if (chunks.length > 1) {{ pdfMulti += 1; multiPages += 1; }}
      if (s3.length > 0) {{ pdfOvers += s3.length; totalOvers += s3.length; }}
      return {{ page, s1, s2, s3, chunks }};
    }});
    return {{ name: pdf.name, pages, pdfChunks, pdfMulti, pdfOvers }};
  }});

  const avgChars = totalChunks ? Math.round(sumChars / totalChunks) : 0;
  document.getElementById("top-stats").innerHTML = `
    <div class="stat-box"><div class="stat-val">${{totalPages}}</div><div class="stat-lbl">Pages Markdown lues</div></div>
    <div class="stat-box"><div class="stat-val">${{totalChunks}}</div><div class="stat-lbl">Chunks générés</div></div>
    <div class="stat-box"><div class="stat-val">${{avgChars}} car.</div><div class="stat-lbl">Taille moyenne (~${{Math.round(avgChars / 4)}} tokens)</div></div>
    <div class="stat-box"><div class="stat-val">${{multiPages}}</div><div class="stat-lbl">Pages multi-chunks</div></div>
    <div class="stat-box"><div class="stat-val" style="color:var(--amber);">${{totalOvers}}</div><div class="stat-lbl">Blocs hors-taille (&gt; max_chars)</div></div>
  `;

  const pdfSel = document.getElementById("pdf-select");
  pdfSel.innerHTML = computedPdfs.map((p, idx) =>
    `<option value="${{idx}}" ${{idx === selectedPdfIdx ? "selected" : ""}}>${{esc(p.name)}} (${{p.pages.length}} p. → ${{p.pdfChunks}} chunks, ${{p.pdfOvers}} hors-taille)</option>`
  ).join("");

  applyFilters(false);
}}

function applyFilters(resetCursor) {{
  const pdf = computedPdfs[selectedPdfIdx];
  if (!pdf) return;
  const onlyMulti = document.getElementById("chk-multi").checked;
  const onlyOver = document.getElementById("chk-over").checked;
  const q = document.getElementById("txt-search").value.trim().toLowerCase();

  filteredIndices = [];
  pdf.pages.forEach((item, idx) => {{
    if (onlyMulti && item.chunks.length <= 1) return;
    if (onlyOver && item.s3.length === 0) return;
    if (q && !item.page.text.toLowerCase().includes(q)) return;
    filteredIndices.push(idx);
  }});

  if (resetCursor || cursorPos >= filteredIndices.length) cursorPos = 0;

  const pageSel = document.getElementById("page-select");
  if (filteredIndices.length === 0) {{
    pageSel.innerHTML = `<option value="">Aucune page ne correspond aux filtres</option>`;
  }} else {{
    pageSel.innerHTML = filteredIndices.map((pIdx, pos) => {{
      const it = pdf.pages[pIdx];
      const overTag = it.s3.length ? ` · ${{it.s3.length}} hors-taille` : "";
      return `<option value="${{pos}}" ${{pos === cursorPos ? "selected" : ""}}>Page ${{it.page.page}} (${{it.page.text.length}} car. → ${{it.chunks.length}} chunk${{it.chunks.length > 1 ? "s" : ""}}${{overTag}})</option>`;
    }}).join("");
  }}
  renderPage();
}}

function renderPage() {{
  const pdf = computedPdfs[selectedPdfIdx];
  const prevBtn = document.getElementById("btn-prev");
  const nextBtn = document.getElementById("btn-next");

  if (!pdf || filteredIndices.length === 0) {{
    prevBtn.disabled = true;
    nextBtn.disabled = true;
    document.getElementById("page-counter").textContent = "0 / 0";
    document.getElementById("left-text").textContent = "Aucune page à afficher.";
    document.getElementById("right-content").innerHTML = "";
    return;
  }}

  prevBtn.disabled = cursorPos <= 0;
  nextBtn.disabled = cursorPos >= filteredIndices.length - 1;
  document.getElementById("page-select").value = String(cursorPos);
  document.getElementById("page-counter").textContent = `${{cursorPos + 1}} / ${{filteredIndices.length}} pages filtrées`;

  const it = pdf.pages[filteredIndices[cursorPos]];
  const totalParas = it.s2.reduce((acc, s) => acc + s.paragraphs.length, 0);

  document.getElementById("meta-1").textContent = `${{it.s1.sections.length}} section(s) sur cette page`;
  document.getElementById("meta-2").textContent = `${{totalParas}} paragraphe(s) → ${{it.chunks.length}} morceau(x)`;
  document.getElementById("meta-3").textContent = it.s3.length ? `${{it.s3.length}} bloc(s) découpé(s)` : "Aucun bloc hors-taille ici";
  document.getElementById("meta-4").textContent = `${{it.chunks.length}} Chunk(s) préfixé(s)`;

  document.getElementById("left-title").textContent = `${{it.page.source}} — Page ${{it.page.page}}`;
  document.getElementById("left-chars").textContent = `${{it.page.text.length}} car.`;
  document.getElementById("section-state").innerHTML = `
    <span><code>current_section</code> en entrée :</span>
    <span class="pill purple">${{esc(it.s1.secBefore)}}</span>
    <span>→ en sortie :</span>
    <span class="pill green">${{esc(it.s1.secAfter)}}</span>
  `;
  document.getElementById("left-text").innerHTML = hlHeadings(it.page.text);

  const rTitle = document.getElementById("right-title");
  const rBadge = document.getElementById("right-badge");
  const rExplain = document.getElementById("right-explain");
  const rContent = document.getElementById("right-content");

  if (activeFn === 1) {{
    rTitle.textContent = "Sortie de _split_page_into_sections()";
    rBadge.textContent = `${{it.s1.sections.length}} couple(s) (section, body)`;
    rExplain.textContent = "Chaque titre Markdown (#) ouvre un nouveau bloc et met à jour current_section pour les pages suivantes.";
    rContent.innerHTML = it.s1.sections.map((sec, i) => `
      <div class="item-card">
        <div class="item-head">
          <span class="pill blue">Section #${{i + 1}} : ${{esc(sec.section)}}</span>
          <span style="color:var(--muted);">${{sec.body.length}} car.</span>
        </div>
        <div class="pre-box">${{hlHeadings(sec.body)}}</div>
      </div>
    `).join("");
  }} else if (activeFn === 2) {{
    rTitle.textContent = "Sortie de _split_section_paragraphs()";
    rBadge.textContent = `${{totalParas}} paragraphe(s) → ${{it.chunks.length}} morceau(x)`;
    rExplain.textContent = `Dans chaque section, les paragraphes (\\n\\n) sont regroupés dans un tampon tant que le total reste <= ${{maxChars}} car.`;
    rContent.innerHTML = it.s2.map(sec => `
      <div class="item-card">
        <div class="item-head">
          <strong>Section : ${{esc(sec.section)}}</strong>
          <span class="pill blue">${{sec.paragraphs.length}} para. → ${{sec.pieces.length}} morceau(x)</span>
        </div>
        <div style="font-size:0.76rem; color:var(--muted); margin-bottom:6px;">Paragraphes découpés :</div>
        ${{sec.paragraphs.map((p, i) => `
          <div class="item-card ${{p.length > maxChars ? "over" : ""}}" style="padding:8px 10px; background:rgba(0,0,0,0.22);">
            <div class="item-head" style="margin-bottom:4px;">
              <span>Paragraphe #${{i + 1}}</span>
              <span class="pill ${{p.length > maxChars ? "amber" : "green"}}">${{p.length}} / ${{maxChars}} car.${{p.length > maxChars ? " (dépasse -> Étape 3)" : ""}}</span>
            </div>
            <div style="font-family:monospace; font-size:0.75rem; white-space:pre-wrap;">${{esc(p)}}</div>
          </div>
        `).join("")}}
      </div>
    `).join("");
  }} else if (activeFn === 3) {{
    rTitle.textContent = "Sortie de _split_oversized_block()";
    rBadge.textContent = `${{it.s3.length}} bloc(s) hors-taille`;
    rExplain.textContent = `Appelée seulement si un seul paragraphe dépasse ${{maxChars}} car. Pas = max_chars - overlap = ${{maxChars - Math.min(overlap, maxChars - 20)}} car.`;
    if (it.s3.length === 0) {{
      rContent.innerHTML = `<div class="item-card">Aucun paragraphe ne dépasse <code>${{maxChars}}</code> caractères sur cette page. Coche <strong>Blocs hors-taille uniquement</strong> dans la barre du haut (ou baisse <code>max_chars</code>) pour voir cette fonction en action.</div>`;
    }} else {{
      rContent.innerHTML = it.s3.map((o, idx) => `
        <div class="item-card over">
          <div class="item-head">
            <strong>Bloc #${{idx + 1}} · ${{esc(o.section)}}</strong>
            <span class="pill amber">${{o.original.length}} car. → ${{o.slices.length}} tranches (pas ${{o.step}})</span>
          </div>
          ${{o.slices.map((sl, si) => {{
            const ovLen = si > 0 ? Math.min(o.safeOv, sl.text.length) : 0;
            const head = ovLen ? `<span class="hl-overlap">${{esc(sl.text.slice(0, ovLen))}}</span>` : "";
            const rest = esc(sl.text.slice(ovLen));
            return `
              <div class="pre-box" style="margin-bottom:8px;">
                <div style="margin-bottom:4px;">
                  <span class="pill blue">Tranche #${{si + 1}} [${{sl.start}}..${{sl.end}}]</span>
                  ${{ovLen ? `<span class="pill purple">overlap surligné (${{ovLen}} car.)</span>` : ""}}
                </div>${{head}}${{rest}}</div>
            `;
          }}).join("")}}
        </div>
      `).join("");
    }}
  }} else {{
    rTitle.textContent = "Résultat final : chunk_pages_contextual()";
    rBadge.textContent = `${{it.chunks.length}} Chunk(s)`;
    rExplain.textContent = "Chaque morceau reçoit le préfixe [Document | Page | Section] et un chunk_id déterministe avant d'être envoyé aux embeddings.";
    rContent.innerHTML = it.chunks.map(c => `
      <div class="item-card">
        <div class="item-head">
          <span class="pill blue">${{esc(c.chunk_id)}}</span>
          <span class="pill ${{c.via === "sliding" ? "amber" : "green"}}">${{c.chars}} car. (~${{Math.round(c.chars / 4)}} tokens) · ${{c.via === "sliding" ? "fenêtre glissante" : "regroupé"}}</span>
        </div>
        <div class="prefix-banner">${{esc(c.prefix)}}</div>
        <div class="pre-box">${{esc(c.body)}}</div>
      </div>
    `).join("");
  }}
}}

document.getElementById("pdf-select").addEventListener("change", (e) => {{
  selectedPdfIdx = Number(e.target.value);
  applyFilters(true);
}});
document.getElementById("page-select").addEventListener("change", (e) => {{
  cursorPos = Number(e.target.value);
  renderPage();
}});
document.getElementById("btn-prev").addEventListener("click", () => {{
  if (cursorPos > 0) {{ cursorPos -= 1; renderPage(); }}
}});
document.getElementById("btn-next").addEventListener("click", () => {{
  if (cursorPos < filteredIndices.length - 1) {{ cursorPos += 1; renderPage(); }}
}});
document.getElementById("chk-multi").addEventListener("change", () => applyFilters(true));
document.getElementById("chk-over").addEventListener("change", () => applyFilters(true));
document.getElementById("txt-search").addEventListener("input", () => applyFilters(true));

document.getElementById("fn-tabs").addEventListener("click", (e) => {{
  const btn = e.target.closest(".fn-tab");
  if (!btn) return;
  document.querySelectorAll(".fn-tab").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  activeFn = Number(btn.dataset.fn);
  renderPage();
}});

const rngMax = document.getElementById("rng-max");
const rngOv = document.getElementById("rng-ov");
rngMax.addEventListener("input", () => {{
  maxChars = Number(rngMax.value);
  if (overlap >= maxChars) {{
    overlap = Math.max(0, maxChars - 100);
    rngOv.value = overlap;
    document.getElementById("val-ov").textContent = overlap;
  }}
  document.getElementById("val-max").textContent = maxChars;
  recomputeAll();
}});
rngOv.addEventListener("input", () => {{
  overlap = Math.min(Number(rngOv.value), maxChars - 100);
  rngOv.value = overlap;
  document.getElementById("val-ov").textContent = overlap;
  recomputeAll();
}});

recomputeAll();
</script>
</body>
</html>
"""


def visualize_v2_concept(
    max_chars: int = 1800,
    overlap: int = 200,
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Génère `reports/v2_chunking_concept.html` sur toutes les vraies pages du corpus."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    pages = _load_v1_pages_cached(settings.pdfs_dir)
    by_pdf: dict[str, list[dict]] = {}
    for p in pages:
        by_pdf.setdefault(p.source, []).append({"source": p.source, "page": p.page, "text": p.text})

    out_path = REPORTS_DIR / "v2_chunking_concept.html"
    out_path.write_text(_build_html(by_pdf, max_chars=max_chars, overlap=overlap), encoding="utf-8")
    print(f"Visualiseur v2 page par page généré : {out_path} ({len(pages)} pages sur {len(by_pdf)} PDF)")
    if open_browser:
        open_in_browser(out_path)
    return out_path


if __name__ == "__main__":
    visualize_v2_concept(open_browser="--no-open" not in sys.argv)
