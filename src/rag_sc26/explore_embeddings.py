"""Explorateur visuel approfondi des embeddings et de ChromaDB.

Lit directement la collection ChromaDB locale (zéro appel API Gemini),
calcule la projection PCA 3D, la matrice de similarité cosinus et les
statistiques de distribution, puis génère un rapport HTML autonome
100 % hors-ligne à 4 onglets interactifs :

1. Pipeline « Texte → Tokens → Vecteur → ChromaDB » + empreinte 3 072-D
2. Carte 3D / 2D interactive (PCA) + liens vers les plus proches voisins
3. Comparateur Cosinus A vs B (angle θ + contributions dimension par dimension)
4. Matrice de similarité N×N & distribution globale des scores cosinus

Utilisation :
    uv run python -m rag_sc26.explore_embeddings
    uv run python -m rag_sc26.explore_embeddings --no-open
"""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
from typing import Any

import chromadb
import numpy as np

from rag_sc26.config import Settings
from rag_sc26.visualize import REPORTS_DIR, open_in_browser


def _dir_size_bytes(path: Path) -> int:
    """Calcule la taille totale sur disque d'un dossier (en octets)."""
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _pca_3d(matrix: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """Calcule une PCA 3D en pur NumPy et retourne (coords_Nx3, variance_expliquée_%)."""
    n, d = matrix.shape
    if n == 0:
        return np.zeros((0, 3), dtype=np.float32), [0.0, 0.0, 0.0]
    if n == 1:
        return np.zeros((1, 3), dtype=np.float32), [0.0, 0.0, 0.0]

    centered = matrix - matrix.mean(axis=0, keepdims=True)
    # SVD économique : centered = U @ diag(S) @ Vt
    u, s, _ = np.linalg.svd(centered, full_matrices=False)
    var = (s ** 2) / max(n - 1, 1)
    total_var = float(var.sum())

    k = min(3, u.shape[1])
    coords = np.zeros((n, 3), dtype=np.float32)
    coords[:, :k] = (u[:, :k] * s[:k]).astype(np.float32)

    explained = [0.0, 0.0, 0.0]
    if total_var > 0:
        for idx in range(k):
            explained[idx] = round(float(var[idx] / total_var * 100.0), 2)

    return coords, explained


def _page_sort_key(page: Any) -> tuple[int, str]:
    try:
        return (int(page), str(page))
    except (TypeError, ValueError):
        return (10**9, str(page))


def build_explorer_payload(settings: Settings) -> dict[str, Any]:
    """Lit ChromaDB et prépare toutes les données mathématiques pour l'explorateur HTML."""
    if not settings.chroma_dir.exists():
        raise FileNotFoundError(
            f"Dossier ChromaDB introuvable : {settings.chroma_dir}. "
            "Lance d'abord `uv run python -m rag_sc26.index`."
        )

    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    col = client.get_collection(name=settings.collection_name)
    raw = col.get(include=["embeddings", "documents", "metadatas"])

    ids = raw.get("ids") or []
    embs = raw.get("embeddings")
    docs = raw.get("documents") or []
    metas = raw.get("metadatas") or []

    if not ids or embs is None or len(embs) == 0:
        raise ValueError(
            f"La collection '{settings.collection_name}' est vide dans {settings.chroma_dir}."
        )

    # Trie de façon déterministe par (source, page, chunk_id) pour regrouper la matrice par PDF
    records = []
    for i, cid in enumerate(ids):
        m = metas[i] if i < len(metas) and isinstance(metas[i], dict) else {}
        src = str(m.get("source", "inconnu"))
        page = m.get("page", "?")
        text = docs[i] if i < len(docs) and docs[i] is not None else ""
        records.append((src, _page_sort_key(page), cid, i, m, page, text))
    records.sort(key=lambda r: (r[0], r[1], r[2]))

    order = [r[3] for r in records]
    mat = np.asarray(embs, dtype=np.float32)[order]
    n, dim = mat.shape

    norms = np.linalg.norm(mat, axis=1)
    safe_norms = np.maximum(norms, 1e-12)
    unit = mat / safe_norms[:, None]

    # PCA 3D
    coords_3d, pca_var = _pca_3d(mat)

    # Matrice de similarité cosinus N x N
    sim_matrix = np.clip(unit @ unit.T, -1.0, 1.0)

    # Statistiques globales des paires (triangle supérieur i < j)
    sources_ordered = [r[0] for r in records]
    tri_i, tri_j = np.triu_indices(n, k=1)
    pair_sims = sim_matrix[tri_i, tri_j]

    same_mask = np.array(
        [sources_ordered[i] == sources_ordered[j] for i, j in zip(tri_i, tri_j)],
        dtype=bool,
    )
    same_sims = pair_sims[same_mask]
    diff_sims = pair_sims[~same_mask]

    if len(pair_sims) > 0:
        sim_min = float(pair_sims.min())
        sim_max = float(pair_sims.max())
        sim_p10 = float(np.percentile(pair_sims, 10))
        sim_med = float(np.percentile(pair_sims, 50))
        sim_p90 = float(np.percentile(pair_sims, 90))
        sim_p99 = float(np.percentile(pair_sims, 99))
        best_flat = int(np.argmax(pair_sims))
        worst_flat = int(np.argmin(pair_sims))
        closest_pair = [int(tri_i[best_flat]), int(tri_j[best_flat]), round(float(pair_sims[best_flat]), 4)]
        farthest_pair = [int(tri_i[worst_flat]), int(tri_j[worst_flat]), round(float(pair_sims[worst_flat]), 4)]
    else:
        sim_min = sim_max = sim_p10 = sim_med = sim_p90 = sim_p99 = 0.0
        closest_pair = [0, 0, 1.0]
        farthest_pair = [0, 0, 1.0]

    # Histogramme global (36 classes entre floor(sim_min) et 1.0)
    hist_lo = max(-1.0, round(min(sim_min, 0.4) - 0.02, 2))
    hist_hi = 1.0
    bins = np.linspace(hist_lo, hist_hi, 37)
    hist_same, _ = np.histogram(same_sims, bins=bins) if len(same_sims) else (np.zeros(36, dtype=int), bins)
    hist_diff, _ = np.histogram(diff_sims, bins=bins) if len(diff_sims) else (np.zeros(36, dtype=int), bins)

    # Top-10 voisins par chunk
    top_k_store = min(10, max(0, n - 1))
    chunks_payload: list[dict[str, Any]] = []
    by_source: dict[str, int] = {}

    for idx, (src, _, cid, _, m, page, text) in enumerate(records):
        by_source[src] = by_source.get(src, 0) + 1
        vec = mat[idx]

        # Voisins les plus proches (en excluant soi-même)
        row = sim_matrix[idx].copy()
        row[idx] = -2.0
        if top_k_store > 0:
            nbr_indices = np.argsort(row)[::-1][:top_k_store]
            neighbors = [
                {"idx": int(ni), "score": round(float(row[ni]), 4)}
                for ni in nbr_indices
            ]
        else:
            neighbors = []

        chunks_payload.append(
            {
                "idx": idx,
                "chunk_id": cid,
                "source": src,
                "page": page,
                "metadata": m,
                "text": text,
                "char_len": len(text),
                "word_count": len(text.split()),
                "est_tokens": max(1, round(len(text) / 4)),
                "x": round(float(coords_3d[idx, 0]), 5),
                "y": round(float(coords_3d[idx, 1]), 5),
                "z": round(float(coords_3d[idx, 2]), 5),
                "norm": round(float(norms[idx]), 5),
                "vmin": round(float(vec.min()), 5),
                "vmax": round(float(vec.max()), 5),
                "vmean": round(float(vec.mean()), 5),
                "vstd": round(float(vec.std()), 5),
                "pos_pct": round(float((vec > 0).mean() * 100.0), 1),
                "neighbors": neighbors,
            }
        )

    # Encodage binaire compact en base64 :
    # - embeddings_b64 : Float32 little-endian (N * D * 4 octets) pour calculs exacts en JS
    # - sim_matrix_b64 : Int16 little-endian (N * N * 2 octets, valeur * 10000) pour heatmap instantanée
    embeddings_b64 = base64.b64encode(np.ascontiguousarray(mat, dtype="<f4").tobytes()).decode("ascii")
    sim_int16 = np.rint(sim_matrix * 10000.0).astype("<i2")
    sim_matrix_b64 = base64.b64encode(np.ascontiguousarray(sim_int16).tobytes()).decode("ascii")

    # Tailles sur disque
    sqlite_path = settings.chroma_dir / "chroma.sqlite3"
    sqlite_bytes = sqlite_path.stat().st_size if sqlite_path.exists() else 0
    total_chroma_bytes = _dir_size_bytes(settings.chroma_dir)

    col_meta = col.metadata or {}

    return {
        "meta": {
            "collection_name": settings.collection_name,
            "embedding_model": settings.embedding_model,
            "space": col_meta.get("hnsw:space", "cosine"),
            "count": n,
            "dim": dim,
            "bytes_per_vector": dim * 4,
            "sqlite_bytes": sqlite_bytes,
            "total_chroma_bytes": total_chroma_bytes,
            "pca_explained_pct": pca_var,
            "by_source": by_source,
        },
        "global_stats": {
            "pair_count": int(len(pair_sims)),
            "same_pdf_pairs": int(len(same_sims)),
            "diff_pdf_pairs": int(len(diff_sims)),
            "min": round(sim_min, 4),
            "p10": round(sim_p10, 4),
            "median": round(sim_med, 4),
            "p90": round(sim_p90, 4),
            "p99": round(sim_p99, 4),
            "max": round(sim_max, 4),
            "mean_same_pdf": round(float(same_sims.mean()), 4) if len(same_sims) else None,
            "mean_diff_pdf": round(float(diff_sims.mean()), 4) if len(diff_sims) else None,
            "closest_pair": closest_pair,
            "farthest_pair": farthest_pair,
            "hist_bins": [round(float(b), 4) for b in bins],
            "hist_same": [int(v) for v in hist_same],
            "hist_diff": [int(v) for v in hist_diff],
        },
        "chunks": chunks_payload,
        "embeddings_b64": embeddings_b64,
        "sim_matrix_b64": sim_matrix_b64,
    }


def _build_explorer_html(payload: dict[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>RAG SC26 — Explorateur d'Embeddings & ChromaDB</title>
  <style>
    :root {{
      --bg: #0b1120;
      --bg-2: #0f172a;
      --panel: #162033;
      --panel-2: #0c1425;
      --border: #263449;
      --border-hi: #38bdf8;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #a855f7;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #f43f5e;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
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
      position: sticky; top: 0; z-index: 40;
      background: rgba(11, 17, 32, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 14px 24px 0 24px;
    }}
    .header-top {{
      display: flex; justify-content: space-between; align-items: center;
      flex-wrap: wrap; gap: 12px; margin-bottom: 12px;
    }}
    .brand h1 {{ margin: 0; font-size: 1.15rem; letter-spacing: -0.01em; }}
    .brand .sub {{ color: var(--muted); font-size: 0.84rem; margin-top: 2px; }}
    .pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pill {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 999px;
      padding: 4px 11px; font-size: 0.78rem; color: var(--muted);
    }}
    .pill strong {{ color: var(--accent); font-weight: 600; }}
    .tabs {{ display: flex; gap: 4px; overflow-x: auto; }}
    .tab-btn {{
      background: transparent; color: var(--muted); border: none;
      border-bottom: 2px solid transparent; padding: 10px 16px;
      font-size: 0.88rem; font-weight: 600; cursor: pointer; white-space: nowrap;
      transition: color .15s, border-color .15s, background .15s;
      border-radius: 6px 6px 0 0;
    }}
    .tab-btn:hover {{ color: var(--text); background: rgba(56, 189, 248, 0.06); }}
    .tab-btn.active {{
      color: var(--accent); border-bottom-color: var(--accent);
      background: rgba(56, 189, 248, 0.1);
    }}
    main {{ max-width: 1640px; margin: 0 auto; padding: 20px 24px 40px 24px; }}
    .tab-panel {{ display: none; gap: 18px; flex-direction: column; }}
    .tab-panel.active {{ display: flex; }}

    .edu-banner {{
      background: linear-gradient(135deg, rgba(56,189,248,0.10), rgba(168,85,247,0.08));
      border: 1px solid rgba(56,189,248,0.3);
      border-radius: 10px; padding: 12px 16px; font-size: 0.86rem; color: #dbeafe;
    }}
    .edu-banner strong {{ color: #fff; }}

    .card {{
      background: var(--panel); border: 1px solid var(--border);
      border-radius: 10px; overflow: hidden;
    }}
    .card-hd {{
      padding: 10px 14px; border-bottom: 1px solid var(--border);
      background: #131c2e; display: flex; justify-content: space-between;
      align-items: center; gap: 10px; flex-wrap: wrap;
      font-size: 0.88rem; font-weight: 600;
    }}
    .card-bd {{ padding: 14px; background: var(--panel-2); }}

    .controls {{
      display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
    }}
    select, input[type="text"], input[type="range"] {{
      background: var(--bg-2); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 6px 10px; font-size: 0.84rem;
    }}
    select {{ max-width: 360px; }}
    .btn {{
      background: var(--panel); color: var(--text); border: 1px solid var(--border);
      border-radius: 6px; padding: 6px 12px; font-size: 0.82rem; font-weight: 600;
      cursor: pointer; transition: border-color .15s, background .15s;
    }}
    .btn:hover {{ border-color: var(--accent); background: rgba(56,189,248,0.12); }}
    .btn.primary {{ background: rgba(56,189,248,0.18); border-color: var(--accent); color: #e0f2fe; }}
    .btn.active {{ background: var(--accent); color: #082f49; border-color: var(--accent); }}
    .btn-sm {{ padding: 4px 8px; font-size: 0.76rem; }}

    .kpi-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }}
    .kpi {{
      background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px;
    }}
    .kpi .v {{ font-size: 1.12rem; font-weight: 700; color: var(--accent); font-family: var(--mono); }}
    .kpi .l {{ font-size: 0.75rem; color: var(--muted); margin-top: 2px; }}

    /* Tab 1: Pipeline */
    .pipeline-grid {{
      display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; align-items: stretch;
    }}
    @media (max-width: 1150px) {{ .pipeline-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
    @media (max-width: 680px) {{ .pipeline-grid {{ grid-template-columns: 1fr; }} }}
    .pipe-step {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
      padding: 14px; display: flex; flex-direction: column; gap: 10px; position: relative;
    }}
    .pipe-step .step-num {{
      display: inline-flex; align-items: center; gap: 8px; font-weight: 700; font-size: 0.88rem;
    }}
    .pipe-step .num-badge {{
      width: 22px; height: 22px; border-radius: 50%; background: rgba(56,189,248,0.2);
      color: var(--accent); display: inline-flex; align-items: center; justify-content: center;
      font-size: 0.76rem; font-family: var(--mono);
    }}
    .token-cloud {{
      display: flex; flex-wrap: wrap; gap: 4px; max-height: 150px; overflow: auto;
      background: #070d19; border: 1px solid var(--border); border-radius: 6px; padding: 8px;
    }}
    .tok {{
      padding: 2px 5px; border-radius: 4px; font-family: var(--mono); font-size: 0.74rem;
      border: 1px solid rgba(255,255,255,0.08);
    }}
    pre.code-box {{
      margin: 0; padding: 10px; background: #070d19; border: 1px solid var(--border);
      border-radius: 6px; font-family: var(--mono); font-size: 0.77rem; line-height: 1.45;
      max-height: 185px; overflow: auto; white-space: pre-wrap; word-break: break-word;
      color: #cbd5e1;
    }}
    .two-col {{ display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; align-items: start; }}
    .two-col-eq {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }}
    @media (max-width: 1020px) {{ .two-col, .two-col-eq {{ grid-template-columns: 1fr; }} }}

    canvas.viz {{
      width: 100%; display: block; background: #070d19;
      border: 1px solid var(--border); border-radius: 8px;
    }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 12px; font-size: 0.79rem; color: var(--muted); }}
    .swatch {{
      display: inline-block; width: 10px; height: 10px; border-radius: 50%;
      margin-right: 5px; vertical-align: middle;
    }}
    .hover-readout {{
      font-family: var(--mono); font-size: 0.78rem; color: var(--muted);
      min-height: 20px; margin-top: 6px;
    }}
    .dim-table {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 10px;
      font-family: var(--mono); font-size: 0.76rem;
    }}
    .dim-list {{
      background: #070d19; border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px;
    }}
    .dim-row {{ display: flex; justify-content: space-between; padding: 2px 0; }}
    .pos {{ color: #38bdf8; }}
    .neg {{ color: #f43f5e; }}
    .good {{ color: #22c55e; }}

    /* Tab 2: Map */
    .map-wrap {{ position: relative; }}
    .tooltip {{
      position: fixed; pointer-events: none; z-index: 100; display: none;
      background: rgba(15, 23, 42, 0.96); border: 1px solid var(--accent);
      border-radius: 8px; padding: 8px 10px; max-width: 320px;
      font-size: 0.78rem; box-shadow: 0 10px 25px rgba(0,0,0,0.45);
    }}
    .nbr-item {{
      display: flex; align-items: center; gap: 8px; justify-content: space-between;
      background: var(--bg-2); border: 1px solid var(--border); border-radius: 6px;
      padding: 6px 8px; margin-bottom: 6px; font-size: 0.8rem;
    }}
    .nbr-item:hover {{ border-color: var(--accent); }}
    .nbr-bar-bg {{
      width: 72px; height: 6px; background: #1e293b; border-radius: 3px; overflow: hidden;
    }}
    .nbr-bar-fg {{ height: 100%; background: var(--ok); }}

    /* Tab 3: Comparator */
    .math-strip {{
      display: flex; flex-wrap: wrap; gap: 14px; align-items: center; justify-content: space-between;
      background: #070d19; border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px;
      font-family: var(--mono); font-size: 0.84rem;
    }}
    .score-big {{ font-size: 1.55rem; font-weight: 800; color: var(--ok); }}
    mark.shared {{
      background: rgba(56, 189, 248, 0.25); color: #e0f2fe;
      padding: 0 2px; border-radius: 3px;
    }}
    .chunk-pre {{
      margin: 0; padding: 10px; background: #070d19; border: 1px solid var(--border);
      border-radius: 6px; max-height: 240px; overflow: auto; white-space: pre-wrap;
      word-break: break-word; font-family: var(--mono); font-size: 0.79rem; line-height: 1.5;
    }}
  </style>
</head>
<body>
  <header>
    <div class="header-top">
      <div class="brand">
        <h1>Explorateur d'Embeddings & ChromaDB — RAG SC26</h1>
        <div class="sub">Comprendre comment le texte devient un vecteur de haute dimension et comment la similarité cosinus organise ta base</div>
      </div>
      <div class="pills" id="header-pills"></div>
    </div>
    <nav class="tabs" id="tab-nav">
      <button class="tab-btn active" data-tab="pipeline">1. Pipeline Texte → Vecteur</button>
      <button class="tab-btn" data-tab="map">2. Carte 3D / 2D & Voisins</button>
      <button class="tab-btn" data-tab="compare">3. Comparateur Cosinus A vs B</button>
      <button class="tab-btn" data-tab="matrix">4. Matrice & Distribution</button>
    </nav>
  </header>

  <main>
    <!-- ==================== TAB 1 : PIPELINE ==================== -->
    <section class="tab-panel active" id="tab-pipeline">
      <div class="edu-banner">
        <strong>Comment naît un embedding ?</strong> Chaque chunk de texte est envoyé à <strong>gemini-embedding-001</strong>
        avec <code>task_type="RETRIEVAL_DOCUMENT"</code>. Le modèle transforme le sens global du texte en un point
        dans un espace à <strong id="edu-dim">3 072</strong> dimensions, puis ChromaDB enregistre côte à côte
        l'identifiant, les métadonnées, le texte brut et ce tableau de nombres flottants.
      </div>

      <div class="card">
        <div class="card-hd">
          <span>Sélectionne un chunk réel de ta ChromaDB à disséquer</span>
          <div class="controls">
            <select id="p1-chunk-select"></select>
            <button class="btn" id="p1-random-btn">Chunk aléatoire</button>
            <button class="btn primary" id="p1-to-map-btn">Voir sur la carte 3D →</button>
          </div>
        </div>
        <div class="card-bd">
          <div class="pipeline-grid" id="p1-pipeline"></div>
        </div>
      </div>

      <div class="two-col">
        <div class="card">
          <div class="card-hd">
            <span>Empreinte complète du vecteur (toutes les dimensions)</span>
            <span style="font-size:0.78rem; color:var(--muted);">Bleu = négatif · Noir = 0 · Cyan/Ambre = positif</span>
          </div>
          <div class="card-bd">
            <canvas id="p1-fingerprint" class="viz" height="150"></canvas>
            <div class="hover-readout" id="p1-fp-hover">Survole l'empreinte pour inspecter la valeur exacte de chaque dimension.</div>
            <div class="dim-table" id="p1-extrema"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-hd">
            <span>Distribution des valeurs du vecteur</span>
            <span id="p1-norm-badge" style="font-family:var(--mono); font-size:0.78rem; color:var(--ok);"></span>
          </div>
          <div class="card-bd">
            <canvas id="p1-hist" class="viz" height="215"></canvas>
            <div style="font-size:0.8rem; color:var(--muted); margin-top:10px;">
              Les composantes d'un vecteur normalisé en 3 072 dimensions suivent une courbe en cloche centrée près de 0
              (écart-type ≈ 1/√3072 ≈ 0.018). Aucune dimension isolée ne code un mot précis : c'est la
              <strong>combinaison des 3 072 coordonnées</strong> qui encode le sens.
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== TAB 2 : CARTE 3D / 2D ==================== -->
    <section class="tab-panel" id="tab-map">
      <div class="edu-banner">
        <strong>Passer de 3 072 dimensions à 3D / 2D (PCA) :</strong> impossible de dessiner un espace à 3 072 axes !
        La <strong>PCA</strong> (Analyse en Composantes Principales) projette tes vecteurs sur les 3 directions qui capturent
        le plus de variance (<strong id="edu-pca-var"></strong>). Deux points proches sur la carte ont souvent un sens proche,
        mais les <strong>scores cosinus exacts</strong> affichés sur les liens sont calculés dans l'espace complet à 3 072 dimensions.
      </div>

      <div class="two-col">
        <div class="card">
          <div class="card-hd">
            <div class="controls">
              <button class="btn active" id="m-mode-3d">3D (PCA)</button>
              <button class="btn" id="m-mode-2d">2D (PCA)</button>
              <select id="m-source-filter"></select>
              <input type="text" id="m-search" placeholder="Filtrer par mot..." />
            </div>
            <div class="controls">
              <label style="font-size:0.78rem; color:var(--muted);">Voisins k=<span id="m-k-val">5</span>
                <input type="range" id="m-k-slider" min="1" max="10" value="5" style="width:76px; vertical-align:middle;" />
              </label>
              <button class="btn btn-sm" id="m-reset-btn">Réinitialiser vue</button>
            </div>
          </div>
          <div class="card-bd">
            <div class="legend" id="m-legend" style="margin-bottom:10px;"></div>
            <div class="map-wrap">
              <canvas id="m-canvas" class="viz" height="520" style="cursor:grab;"></canvas>
            </div>
            <div style="font-size:0.78rem; color:var(--muted); margin-top:8px;">
              Glisser pour tourner (3D) ou déplacer (2D) · Molette pour zoomer · Cliquer un point pour inspecter son vecteur et ses k plus proches voisins.
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-hd">
            <span>Inspecteur du chunk sélectionné</span>
            <span id="m-sel-id" style="font-family:var(--mono); font-size:0.8rem; color:var(--accent);"></span>
          </div>
          <div class="card-bd" id="m-inspector"></div>
        </div>
      </div>
    </section>

    <!-- ==================== TAB 3 : COMPARATEUR A vs B ==================== -->
    <section class="tab-panel" id="tab-compare">
      <div class="edu-banner">
        <strong>Comment ChromaDB mesure la similarité ?</strong> Ta collection utilise <code>hnsw:space = "cosine"</code>.
        Comme les vecteurs sont normalisés (‖A‖ = ‖B‖ = 1), la similarité cosinus vaut simplement le
        <strong>produit scalaire</strong> ∑(a<sub>i</sub> × b<sub>i</sub>) sur les 3 072 dimensions.
        Plus les deux vecteurs pointent dans la même direction (angle θ petit), plus cos(θ) tend vers 1 et plus la distance ChromaDB (1 − cos θ) tend vers 0.
      </div>

      <div class="card">
        <div class="card-hd">
          <div class="controls">
            <span style="color:var(--accent);">A :</span>
            <select id="c-select-a"></select>
            <span style="color:var(--accent-2);">B :</span>
            <select id="c-select-b"></select>
          </div>
          <div class="controls">
            <button class="btn btn-sm" id="c-preset-closest">Paire la plus proche</button>
            <button class="btn btn-sm" id="c-preset-neighbor">Plus proche voisin de A</button>
            <button class="btn btn-sm" id="c-preset-farthest">Paire la plus éloignée</button>
          </div>
        </div>
        <div class="card-bd" style="display:flex; flex-direction:column; gap:14px;">
          <div class="math-strip" id="c-math-strip"></div>

          <div class="two-col">
            <div style="display:flex; flex-direction:column; gap:8px;">
              <div style="font-size:0.84rem; font-weight:600;">Empreintes comparées & contributions dimension par dimension (a<sub>i</sub> × b<sub>i</sub>)</div>
              <canvas id="c-diff-canvas" class="viz" height="250"></canvas>
              <div class="hover-readout" id="c-diff-hover">Survole le graphique pour inspecter a<sub>i</sub>, b<sub>i</sub> et leur produit sur chaque dimension.</div>
            </div>
            <div style="display:flex; flex-direction:column; gap:8px;">
              <div style="font-size:0.84rem; font-weight:600;">Interprétation géométrique : angle θ sur le cercle unité</div>
              <canvas id="c-angle-canvas" class="viz" height="250"></canvas>
              <div class="hover-readout" id="c-contrib-summary"></div>
            </div>
          </div>

          <div class="two-col-eq">
            <div>
              <div style="font-size:0.82rem; font-weight:600; color:var(--accent); margin-bottom:6px;" id="c-title-a"></div>
              <div class="chunk-pre" id="c-text-a"></div>
            </div>
            <div>
              <div style="font-size:0.82rem; font-weight:600; color:var(--accent-2); margin-bottom:6px;" id="c-title-b"></div>
              <div class="chunk-pre" id="c-text-b"></div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- ==================== TAB 4 : MATRICE & DISTRIBUTION ==================== -->
    <section class="tab-panel" id="tab-matrix">
      <div class="edu-banner">
        <strong>Calibrer l'échelle de gemini-embedding-001 :</strong> dans un espace à 3 072 dimensions, deux chunks sans rapport
        n'ont pas un cosinus de 0, mais souvent autour de <strong>0.55–0.65</strong> (phénomène d'anisotropie des modèles d'embeddings).
        Cette vue calcule les <strong id="edu-pair-count"></strong> paires possibles de ton corpus pour voir la vraie différence entre
        chunks du <strong>même PDF</strong> et de <strong>PDF différents</strong>.
      </div>

      <div class="kpi-row" id="x-kpis"></div>

      <div class="two-col">
        <div class="card">
          <div class="card-hd">
            <span>Matrice de similarité cosinus (N × N, groupée par PDF)</span>
            <div class="controls">
              <button class="btn btn-sm active" id="x-scale-adapt">Échelle adaptative</button>
              <button class="btn btn-sm" id="x-scale-abs">Échelle 0 → 1</button>
            </div>
          </div>
          <div class="card-bd">
            <canvas id="x-matrix-canvas" class="viz" height="460" style="cursor:crosshair;"></canvas>
            <div class="hover-readout" id="x-matrix-hover">Survole une cellule pour voir la paire · Clique pour l'ouvrir dans le Comparateur A vs B.</div>
          </div>
        </div>

        <div class="card">
          <div class="card-hd">
            <span>Distribution globale des scores cosinus</span>
            <div class="legend">
              <span><span class="swatch" style="background:#38bdf8;"></span>Même PDF</span>
              <span><span class="swatch" style="background:#a855f7;"></span>PDF différents</span>
            </div>
          </div>
          <div class="card-bd">
            <canvas id="x-hist-canvas" class="viz" height="360"></canvas>
            <div style="font-size:0.8rem; color:var(--muted); margin-top:12px;" id="x-hist-note"></div>
          </div>
        </div>
      </div>
    </section>
  </main>

  <div class="tooltip" id="tooltip"></div>

  <script>
    const DATA = {data_json};
    const CHUNKS = DATA.chunks;
    const N = DATA.meta.count;
    const D = DATA.meta.dim;
    const PALETTE = ["#38bdf8", "#a855f7", "#22c55e", "#f59e0b", "#f43f5e", "#14b8a6", "#eab308", "#ec4899"];
    const SOURCES = Object.keys(DATA.meta.by_source).sort();
    const COLOR_MAP = Object.fromEntries(SOURCES.map((s, i) => [s, PALETTE[i % PALETTE.length]]));

    // Décodage binaire base64 → Float32Array (embeddings complets) & Int16Array (matrice N×N)
    function decodeBase64ToBytes(b64) {{
      const bin = atob(b64);
      const len = bin.length;
      const bytes = new Uint8Array(len);
      for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
      return bytes.buffer;
    }}
    const EMB_FLAT = new Float32Array(decodeBase64ToBytes(DATA.embeddings_b64));
    const SIM_INT16 = new Int16Array(decodeBase64ToBytes(DATA.sim_matrix_b64));

    function getVec(idx) {{
      return EMB_FLAT.subarray(idx * D, (idx + 1) * D);
    }}
    function getSim(i, j) {{
      return SIM_INT16[i * N + j] / 10000.0;
    }}

    function escapeHtml(str) {{
      return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}
    function fmtBytes(b) {{
      if (b >= 1048576) return (b / 1048576).toFixed(2) + " Mo";
      if (b >= 1024) return (b / 1024).toFixed(1) + " Ko";
      return b + " o";
    }}
    function setupCanvas(canvas, cssHeight) {{
      const dpr = window.devicePixelRatio || 1;
      const w = canvas.clientWidth || 600;
      const h = cssHeight || canvas.clientHeight || 300;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      canvas.style.height = h + "px";
      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      return {{ ctx, w, h }};
    }}

    // Couleur divergente bleu (-) -> noir (0) -> cyan/ambre (+)
    function valToColor(v, scale) {{
      const t = Math.max(-1, Math.min(1, v / (scale || 0.08)));
      if (t >= 0) {{
        const r = Math.round(15 + t * 235);
        const g = Math.round(23 + t * 185);
        const b = Math.round(42 + (1 - t * 0.5) * 180 * t);
        return `rgb(${{r}},${{g}},${{b}})`;
      }} else {{
        const a = -t;
        const r = Math.round(15 + a * 225);
        const g = Math.round(23 + a * 35);
        const b = Math.round(42 + a * 90);
        return `rgb(${{r}},${{g}},${{b}})`;
      }}
    }}

    // Couleur séquentielle pour heatmap de similarité
    function simToColor(t) {{
      const c = Math.max(0, Math.min(1, t));
      // Palette sombre -> bleu -> cyan -> vert -> jaune
      let r, g, b;
      if (c < 0.35) {{
        const k = c / 0.35;
        r = 10 + k * 20; g = 18 + k * 55; b = 38 + k * 110;
      }} else if (c < 0.7) {{
        const k = (c - 0.35) / 0.35;
        r = 30 + k * 15; g = 73 + k * 135; b = 148 + k * 80;
      }} else {{
        const k = (c - 0.7) / 0.3;
        r = 45 + k * 205; g = 208 + k * 35; b = 228 - k * 170;
      }}
      return `rgb(${{Math.round(r)}},${{Math.round(g)}},${{Math.round(b)}})`;
    }}

    // ==================== HEADER & TABS ====================
    function renderHeader() {{
      const m = DATA.meta;
      document.getElementById("header-pills").innerHTML = [
        `Collection <strong>${{escapeHtml(m.collection_name)}}</strong>`,
        `Modèle <strong>${{escapeHtml(m.embedding_model)}}</strong>`,
        `<strong>${{m.count}}</strong> vecteurs × <strong>${{m.dim}}</strong> dims`,
        `Disque ChromaDB <strong>${{fmtBytes(m.total_chroma_bytes)}}</strong>`,
      ].map(s => `<span class="pill">${{s}}</span>`).join("");

      document.getElementById("edu-dim").textContent = m.dim.toLocaleString("fr-FR");
      const pv = m.pca_explained_pct;
      document.getElementById("edu-pca-var").textContent =
        `PC1: ${{pv[0]}}% · PC2: ${{pv[1]}}% · PC3: ${{pv[2]}}% (total ${{(pv[0]+pv[1]+pv[2]).toFixed(1)}}%)`;
      document.getElementById("edu-pair-count").textContent =
        DATA.global_stats.pair_count.toLocaleString("fr-FR");
    }}

    let activeTab = "pipeline";
    function switchTab(tab) {{
      activeTab = tab;
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
      document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === "tab-" + tab));
      if (tab === "pipeline") renderTab1();
      else if (tab === "map") renderMap();
      else if (tab === "compare") renderCompare();
      else if (tab === "matrix") renderMatrixTab();
    }}
    document.querySelectorAll(".tab-btn").forEach(btn => {{
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    }});

    function populateChunkSelect(sel, selectedIdx) {{
      sel.innerHTML = CHUNKS.map(c =>
        `<option value="${{c.idx}}" ${{c.idx === selectedIdx ? "selected" : ""}}>[#${{c.idx}}] ${{escapeHtml(c.source)}} — p.${{c.page}} (${{escapeHtml(c.chunk_id)}})</option>`
      ).join("");
    }}

    // ==================== TAB 1 : PIPELINE ====================
    let p1Idx = 0;

    function renderTab1() {{
      const c = CHUNKS[p1Idx];
      const vec = getVec(p1Idx);
      const tokenColors = ["rgba(56,189,248,0.18)", "rgba(168,85,247,0.18)", "rgba(34,197,94,0.18)", "rgba(245,158,11,0.18)"];
      // Découpage pédagogique en pseudo-tokens (mots / sous-mots de ~4-6 caractères)
      const snippet = c.text.slice(0, 320);
      const pseudoTokens = [];
      for (const word of snippet.split(/(\\s+)/)) {{
        if (!word.trim()) continue;
        if (word.length <= 6) pseudoTokens.push(word);
        else {{
          for (let k = 0; k < word.length; k += 5) pseudoTokens.push(word.slice(k, k + 5));
        }}
        if (pseudoTokens.length >= 42) break;
      }}

      const sampleNums = Array.from(vec.slice(0, 8)).map(v => v.toFixed(5)).join(", ");
      const chromaRecord = JSON.stringify({{
        id: c.chunk_id,
        metadata: c.metadata,
        document: c.text.slice(0, 110) + (c.text.length > 110 ? "..." : ""),
        embedding: `[${{D}} floats Float32 : ${{(vec[0]).toFixed(4)}}, ${{(vec[1]).toFixed(4)}}, ..., ${{(vec[D-1]).toFixed(4)}}]`
      }}, null, 2);

      document.getElementById("p1-pipeline").innerHTML = `
        <div class="pipe-step">
          <div class="step-num"><span class="num-badge">1</span> Texte brut (Chunk)</div>
          <div style="font-size:0.78rem; color:var(--muted);">
            <strong>${{escapeHtml(c.source)}}</strong> · page ${{c.page}}<br/>
            ${{c.char_len}} caractères · ${{c.word_count}} mots
          </div>
          <pre class="code-box">${{escapeHtml(c.text.slice(0, 380))}}${{c.text.length > 380 ? "\\n[…]" : ""}}</pre>
        </div>

        <div class="pipe-step">
          <div class="step-num"><span class="num-badge">2</span> Découpage en tokens</div>
          <div style="font-size:0.78rem; color:var(--muted);">
            Estimation ≈ <strong>${{c.est_tokens}} tokens</strong> (~4 car./token)<br/>
            API : <code>task_type="RETRIEVAL_DOCUMENT"</code>
          </div>
          <div class="token-cloud">
            ${{pseudoTokens.map((t, i) => `<span class="tok" style="background:${{tokenColors[i % 4]}}">${{escapeHtml(t)}}</span>`).join("")}}
            <span class="tok" style="color:var(--muted);">…</span>
          </div>
        </div>

        <div class="pipe-step">
          <div class="step-num"><span class="num-badge">3</span> Vecteur ${{D}}-D (Float32)</div>
          <div style="font-size:0.78rem; color:var(--muted);">
            Norme L2 : <strong style="color:var(--ok)">${{c.norm.toFixed(4)}}</strong> · Taille : <strong>${{fmtBytes(D * 4)}}</strong><br/>
            Min ${{c.vmin.toFixed(4)}} · Max ${{c.vmax.toFixed(4)}} · Positifs ${{c.pos_pct}}%
          </div>
          <pre class="code-box">[${{sampleNums}}, … (${{D - 8}} autres)]</pre>
        </div>

        <div class="pipe-step">
          <div class="step-num"><span class="num-badge">4</span> Stocké dans ChromaDB</div>
          <div style="font-size:0.78rem; color:var(--muted);">
            Collection <code>${{escapeHtml(DATA.meta.collection_name)}}</code> · espace <code>${{escapeHtml(DATA.meta.space)}}</code><br/>
            SQLite (${{fmtBytes(DATA.meta.sqlite_bytes)}}) + index HNSW
          </div>
          <pre class="code-box">${{escapeHtml(chromaRecord)}}</pre>
        </div>
      `;

      document.getElementById("p1-norm-badge").textContent =
        `‖v‖₂ = ${{c.norm.toFixed(5)}} · μ = ${{c.vmean.toFixed(5)}} · σ = ${{c.vstd.toFixed(5)}}`;

      drawFingerprint(vec, c);
      drawVecHistogram(vec, c);
      renderExtrema(vec);
    }}

    function drawFingerprint(vec, chunk) {{
      const canvas = document.getElementById("p1-fingerprint");
      const {{ ctx, w, h }} = setupCanvas(canvas, 150);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const scale = Math.max(Math.abs(chunk.vmin), Math.abs(chunk.vmax), 0.05);
      // Dessine une grille 2D (ex. 48 lignes × 64 colonnes = 3072 cellules) ou bande si dim différente
      const rows = D === 3072 ? 32 : Math.max(8, Math.round(Math.sqrt(D / 3)));
      const cols = Math.ceil(D / rows);
      const padX = 8, padY = 8;
      const cellW = (w - 2 * padX) / cols;
      const cellH = (h - 2 * padY) / rows;

      for (let i = 0; i < D; i++) {{
        const r = Math.floor(i / cols);
        const col = i % cols;
        ctx.fillStyle = valToColor(vec[i], scale);
        ctx.fillRect(padX + col * cellW, padY + r * cellH, Math.ceil(cellW), Math.ceil(cellH));
      }}

      canvas._fpMeta = {{ rows, cols, padX, padY, cellW, cellH, vec }};
    }}

    document.getElementById("p1-fingerprint").addEventListener("mousemove", e => {{
      const canvas = e.currentTarget;
      const meta = canvas._fpMeta;
      if (!meta) return;
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left - meta.padX;
      const y = e.clientY - rect.top - meta.padY;
      const col = Math.floor(x / meta.cellW);
      const row = Math.floor(y / meta.cellH);
      const dim = row * meta.cols + col;
      if (col >= 0 && col < meta.cols && row >= 0 && row < meta.rows && dim < D) {{
        const val = meta.vec[dim];
        document.getElementById("p1-fp-hover").innerHTML =
          `Dimension <strong>#${{dim}}</strong> / ${{D - 1}} → valeur = <strong class="${{val >= 0 ? 'pos' : 'neg'}}">${{val >= 0 ? '+' : ''}}${{val.toFixed(6)}}</strong>`;
      }}
    }});

    function renderExtrema(vec) {{
      const indexed = Array.from(vec, (v, i) => [i, v]);
      indexed.sort((a, b) => b[1] - a[1]);
      const topPos = indexed.slice(0, 5);
      const topNeg = indexed.slice(-5).reverse();
      document.getElementById("p1-extrema").innerHTML = `
        <div class="dim-list">
          <div style="color:var(--muted); margin-bottom:4px;">Top 5 dimensions positives</div>
          ${{topPos.map(([i, v]) => `<div class="dim-row"><span>dim #${{i}}</span><span class="pos">+${{v.toFixed(5)}}</span></div>`).join("")}}
        </div>
        <div class="dim-list">
          <div style="color:var(--muted); margin-bottom:4px;">Top 5 dimensions négatives</div>
          ${{topNeg.map(([i, v]) => `<div class="dim-row"><span>dim #${{i}}</span><span class="neg">${{v.toFixed(5)}}</span></div>`).join("")}}
        </div>
      `;
    }}

    function drawVecHistogram(vec, chunk) {{
      const canvas = document.getElementById("p1-hist");
      const {{ ctx, w, h }} = setupCanvas(canvas, 215);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const nBins = 40;
      const lo = Math.min(chunk.vmin, -0.06);
      const hi = Math.max(chunk.vmax, 0.06);
      const step = (hi - lo) / nBins || 1;
      const counts = new Int32Array(nBins);
      for (let i = 0; i < D; i++) {{
        const b = Math.min(nBins - 1, Math.max(0, Math.floor((vec[i] - lo) / step)));
        counts[b]++;
      }}
      const maxC = Math.max(...counts, 1);
      const padL = 38, padR = 14, padT = 18, padB = 28;
      const pw = w - padL - padR, ph = h - padT - padB;
      const bw = pw / nBins;

      // Barres
      for (let b = 0; b < nBins; b++) {{
        const mid = lo + (b + 0.5) * step;
        const bh = (counts[b] / maxC) * ph;
        ctx.fillStyle = mid >= 0 ? "rgba(56,189,248,0.8)" : "rgba(244,63,94,0.75)";
        ctx.fillRect(padL + b * bw + 1, padT + ph - bh, Math.max(1, bw - 2), bh);
      }}

      // Ligne zéro
      if (lo < 0 && hi > 0) {{
        const zx = padL + ((0 - lo) / (hi - lo)) * pw;
        ctx.strokeStyle = "rgba(255,255,255,0.55)";
        ctx.setLineDash([4, 3]);
        ctx.beginPath(); ctx.moveTo(zx, padT); ctx.lineTo(zx, padT + ph); ctx.stroke();
        ctx.setLineDash([]);
      }}

      // Axes
      ctx.strokeStyle = "#334155";
      ctx.beginPath();
      ctx.moveTo(padL, padT + ph); ctx.lineTo(padL + pw, padT + ph);
      ctx.stroke();

      ctx.fillStyle = "#94a3b8";
      ctx.font = "11px monospace";
      ctx.textAlign = "center";
      [lo, 0, hi].forEach(val => {{
        const x = padL + ((val - lo) / (hi - lo)) * pw;
        ctx.fillText(val.toFixed(3), x, h - 8);
      }});
      ctx.textAlign = "right";
      ctx.fillText(String(maxC), padL - 6, padT + 10);
      ctx.fillText("0", padL - 6, padT + ph);
    }}

    // ==================== TAB 2 : CARTE 3D / 2D ====================
    let mapMode = "3d";
    let mapSelIdx = 0;
    let mapK = 5;
    let camYaw = 0.65, camPitch = 0.38, camZoom = 1.0, panX = 0, panY = 0;
    let projectedPts = [];

    // Normalise les coordonnées PCA dans [-1, 1] pour un rendu 3D confortable
    const PCA_NORM = (() => {{
      let maxAbs = 1e-6;
      for (const c of CHUNKS) {{
        maxAbs = Math.max(maxAbs, Math.abs(c.x), Math.abs(c.y), Math.abs(c.z));
      }}
      return CHUNKS.map(c => ({{ x: c.x / maxAbs, y: c.y / maxAbs, z: c.z / maxAbs }}));
    }})();

    function getMapFilteredSet() {{
      const src = document.getElementById("m-source-filter").value;
      const q = document.getElementById("m-search").value.trim().toLowerCase();
      const set = new Set();
      for (const c of CHUNKS) {{
        if (src !== "__all__" && c.source !== src) continue;
        if (q && !c.text.toLowerCase().includes(q) && !c.chunk_id.toLowerCase().includes(q)) continue;
        set.add(c.idx);
      }}
      return set;
    }}

    function project3D(x, y, z, w, h) {{
      const cy = Math.cos(camYaw), sy = Math.sin(camYaw);
      const cp = Math.cos(camPitch), sp = Math.sin(camPitch);
      const x1 = x * cy - z * sy;
      const z1 = x * sy + z * cy;
      const y2 = y * cp - z1 * sp;
      const z2 = y * sp + z1 * cp;
      const persp = 3.2 / (3.2 - z2 * 0.75);
      const scale = Math.min(w, h) * 0.36 * camZoom * persp;
      return {{
        sx: w / 2 + panX + x1 * scale,
        sy: h / 2 + panY - y2 * scale,
        depth: z2,
        persp,
      }};
    }}

    function project2D(x, y, w, h) {{
      const scale = Math.min(w, h) * 0.40 * camZoom;
      return {{
        sx: w / 2 + panX + x * scale,
        sy: h / 2 + panY - y * scale,
        depth: 0,
        persp: 1,
      }};
    }}

    function renderMap() {{
      const canvas = document.getElementById("m-canvas");
      const {{ ctx, w, h }} = setupCanvas(canvas, 520);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const proj = (x, y, z) => mapMode === "3d" ? project3D(x, y, z, w, h) : project2D(x, y, w, h);
      const pv = DATA.meta.pca_explained_pct;

      // Axes & repère
      const o = proj(0, 0, 0);
      const axes = [
        {{ p: proj(1.08, 0, 0), label: `PC1 (${{pv[0]}}%)`, color: "#38bdf8" }},
        {{ p: proj(0, 1.08, 0), label: `PC2 (${{pv[1]}}%)`, color: "#22c55e" }},
      ];
      if (mapMode === "3d") {{
        axes.push({{ p: proj(0, 0, 1.08), label: `PC3 (${{pv[2]}}%)`, color: "#a855f7" }});
        // Cube discret [-1, 1]^3
        const corners = [
          [-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
          [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]
        ].map(c => proj(c[0], c[1], c[2]));
        const edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
        ctx.strokeStyle = "rgba(51,65,85,0.4)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        for (const [a, b] of edges) {{
          ctx.moveTo(corners[a].sx, corners[a].sy);
          ctx.lineTo(corners[b].sx, corners[b].sy);
        }}
        ctx.stroke();
      }} else {{
        // Grille 2D
        ctx.strokeStyle = "rgba(51,65,85,0.35)";
        ctx.lineWidth = 1;
        for (let t = -1; t <= 1; t += 0.5) {{
          const a = proj(t, -1, 0), b = proj(t, 1, 0);
          ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.stroke();
          const c = proj(-1, t, 0), d = proj(1, t, 0);
          ctx.beginPath(); ctx.moveTo(c.sx, c.sy); ctx.lineTo(d.sx, d.sy); ctx.stroke();
        }}
      }}

      ctx.lineWidth = 1.3;
      ctx.font = "11px monospace";
      for (const ax of axes) {{
        ctx.strokeStyle = ax.color;
        ctx.globalAlpha = 0.65;
        ctx.beginPath(); ctx.moveTo(o.sx, o.sy); ctx.lineTo(ax.p.sx, ax.p.sy); ctx.stroke();
        ctx.fillStyle = ax.color;
        ctx.globalAlpha = 0.95;
        ctx.fillText(ax.label, ax.p.sx + 5, ax.p.sy + 4);
      }}
      ctx.globalAlpha = 1;

      const visibleSet = getMapFilteredSet();
      const selChunk = CHUNKS[mapSelIdx];
      const nbrs = selChunk ? selChunk.neighbors.slice(0, mapK) : [];
      const nbrSet = new Set(nbrs.map(n => n.idx));

      // Projete tous les points
      projectedPts = CHUNKS.map((c, idx) => {{
        const p = PCA_NORM[idx];
        const pr = proj(p.x, p.y, p.z);
        return {{ idx, c, ...pr, visible: visibleSet.has(idx) }};
      }});

      // Liens vers les k plus proches voisins du point sélectionné
      if (selChunk && visibleSet.has(mapSelIdx)) {{
        const sp = projectedPts[mapSelIdx];
        for (const nb of nbrs) {{
          const tp = projectedPts[nb.idx];
          ctx.strokeStyle = "rgba(56,189,248,0.75)";
          ctx.lineWidth = 1.5;
          ctx.setLineDash([4, 3]);
          ctx.beginPath(); ctx.moveTo(sp.sx, sp.sy); ctx.lineTo(tp.sx, tp.sy); ctx.stroke();
          ctx.setLineDash([]);
          // Étiquette score cosinus au milieu du lien
          const mx = (sp.sx + tp.sx) / 2;
          const my = (sp.sy + tp.sy) / 2;
          ctx.fillStyle = "rgba(11,17,32,0.85)";
          ctx.fillRect(mx - 19, my - 8, 38, 15);
          ctx.fillStyle = "#38bdf8";
          ctx.font = "10px monospace";
          ctx.textAlign = "center";
          ctx.fillText(nb.score.toFixed(3), mx, my + 3);
        }}
        ctx.textAlign = "left";
      }}

      // Tri par profondeur (painter's algorithm)
      const sorted = [...projectedPts].sort((a, b) => a.depth - b.depth);
      for (const pt of sorted) {{
        if (!pt.visible) continue;
        const isSel = pt.idx === mapSelIdx;
        const isNbr = nbrSet.has(pt.idx);
        const baseR = isSel ? 7.5 : (isNbr ? 6 : 4.2);
        const r = Math.max(2.5, baseR * (mapMode === "3d" ? pt.persp : 1));
        const depthAlpha = mapMode === "3d" ? Math.max(0.32, Math.min(1, 0.72 + pt.depth * 0.28)) : 0.85;

        ctx.beginPath();
        ctx.arc(pt.sx, pt.sy, r, 0, Math.PI * 2);
        ctx.fillStyle = COLOR_MAP[pt.c.source] || "#38bdf8";
        ctx.globalAlpha = isSel || isNbr ? 1 : depthAlpha;
        ctx.fill();

        if (isSel) {{
          ctx.strokeStyle = "#ffffff";
          ctx.lineWidth = 2.5;
          ctx.stroke();
        }} else if (isNbr) {{
          ctx.strokeStyle = "#38bdf8";
          ctx.lineWidth = 1.8;
          ctx.stroke();
        }}
      }}
      ctx.globalAlpha = 1;

      renderMapInspector();
    }}

    function renderMapInspector() {{
      const c = CHUNKS[mapSelIdx];
      if (!c) return;
      document.getElementById("m-sel-id").textContent = `[#${{c.idx}}] ${{c.chunk_id}}`;
      const nbrs = c.neighbors.slice(0, mapK);
      const topNbrIdx = nbrs.length ? nbrs[0].idx : 0;

      document.getElementById("m-inspector").innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
          <div style="font-size:0.84rem;">
            <span class="swatch" style="background:${{COLOR_MAP[c.source]}}"></span>
            <strong>${{escapeHtml(c.source)}}</strong> · p.${{c.page}} · <code>${{c.char_len}} car.</code>
          </div>
          <div class="controls">
            <button class="btn btn-sm" onclick="openInPipeline(${{c.idx}})">Disséquer</button>
            <button class="btn btn-sm primary" onclick="openInCompare(${{c.idx}}, ${{topNbrIdx}})">Comparer au #1 →</button>
          </div>
        </div>

        <div style="font-size:0.77rem; color:var(--muted); margin-bottom:4px;">Empreinte compacte (${{D}} dims · ‖v‖₂ = ${{c.norm.toFixed(4)}}) :</div>
        <canvas id="m-mini-fp" class="viz" height="32" style="margin-bottom:12px;"></canvas>

        <div style="font-size:0.8rem; font-weight:600; margin-bottom:6px;">Top ${{nbrs.length}} plus proches voisins (cosinus exact 3 072-D) :</div>
        <div>
          ${{nbrs.map(nb => {{
            const nc = CHUNKS[nb.idx];
            const pct = Math.max(0, Math.min(100, nb.score * 100));
            return `
              <div class="nbr-item">
                <div style="cursor:pointer; flex:1;" onclick="selectMapChunk(${{nb.idx}})">
                  <span class="swatch" style="background:${{COLOR_MAP[nc.source]}}"></span>
                  <strong>${{escapeHtml(nc.chunk_id)}}</strong>
                  <span style="color:var(--muted);">p.${{nc.page}}</span>
                </div>
                <div style="display:flex; align-items:center; gap:8px;">
                  <div class="nbr-bar-bg"><div class="nbr-bar-fg" style="width:${{pct}}%"></div></div>
                  <span style="font-family:var(--mono); color:var(--ok); width:46px; text-align:right;">${{nb.score.toFixed(3)}}</span>
                  <button class="btn btn-sm" onclick="openInCompare(${{c.idx}}, ${{nb.idx}})">vs</button>
                </div>
              </div>
            `;
          }}).join("")}}
        </div>

        <div style="font-size:0.8rem; font-weight:600; margin:10px 0 6px 0;">Texte du chunk :</div>
        <div class="chunk-pre">${{escapeHtml(c.text)}}</div>
      `;

      // Mini fingerprint
      const mini = document.getElementById("m-mini-fp");
      const {{ ctx, w, h }} = setupCanvas(mini, 32);
      const vec = getVec(c.idx);
      const scale = Math.max(Math.abs(c.vmin), Math.abs(c.vmax), 0.05);
      const bins = Math.min(w, 256);
      const step = D / bins;
      for (let b = 0; b < bins; b++) {{
        const start = Math.floor(b * step);
        const end = Math.min(D, Math.floor((b + 1) * step));
        let sum = 0;
        for (let i = start; i < end; i++) sum += vec[i];
        const avg = sum / Math.max(1, end - start);
        ctx.fillStyle = valToColor(avg * 2.2, scale);
        ctx.fillRect((b / bins) * w, 0, Math.ceil(w / bins), h);
      }}
    }}

    window.selectMapChunk = function(idx) {{
      mapSelIdx = idx;
      renderMap();
    }};
    window.openInPipeline = function(idx) {{
      p1Idx = idx;
      document.getElementById("p1-chunk-select").value = String(idx);
      switchTab("pipeline");
    }};
    window.openInCompare = function(a, b) {{
      cmpA = a; cmpB = b;
      document.getElementById("c-select-a").value = String(a);
      document.getElementById("c-select-b").value = String(b);
      switchTab("compare");
    }};

    // Interactions souris sur la carte 3D/2D
    (() => {{
      const canvas = document.getElementById("m-canvas");
      const tip = document.getElementById("tooltip");
      let dragging = false, moved = false, lastX = 0, lastY = 0;

      canvas.addEventListener("mousedown", e => {{
        dragging = true; moved = false; lastX = e.clientX; lastY = e.clientY;
        canvas.style.cursor = "grabbing";
      }});
      window.addEventListener("mouseup", () => {{
        dragging = false; canvas.style.cursor = "grab";
      }});
      canvas.addEventListener("mousemove", e => {{
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left, my = e.clientY - rect.top;
        if (dragging) {{
          const dx = e.clientX - lastX, dy = e.clientY - lastY;
          if (Math.abs(dx) + Math.abs(dy) > 2) moved = true;
          lastX = e.clientX; lastY = e.clientY;
          if (mapMode === "3d") {{
            camYaw += dx * 0.008;
            camPitch = Math.max(-1.45, Math.min(1.45, camPitch + dy * 0.008));
          }} else {{
            panX += dx; panY += dy;
          }}
          tip.style.display = "none";
          renderMap();
          return;
        }}
        // Survol d'un point
        let best = null, bestD = 11;
        for (const pt of projectedPts) {{
          if (!pt.visible) continue;
          const d = Math.hypot(pt.sx - mx, pt.sy - my);
          if (d < bestD) {{ bestD = d; best = pt; }}
        }}
        if (best) {{
          tip.style.display = "block";
          tip.style.left = (e.clientX + 14) + "px";
          tip.style.top = (e.clientY + 14) + "px";
          tip.innerHTML = `<strong>${{escapeHtml(best.c.chunk_id)}}</strong> · p.${{best.c.page}}<br/>
            <span style="color:var(--muted);">${{escapeHtml(best.c.source)}}</span><br/>
            <div style="margin-top:4px; color:#cbd5e1;">${{escapeHtml(best.c.text.slice(0, 120))}}…</div>`;
        }} else {{
          tip.style.display = "none";
        }}
      }});
      canvas.addEventListener("mouseleave", () => {{ tip.style.display = "none"; }});
      canvas.addEventListener("click", e => {{
        if (moved) return;
        const rect = canvas.getBoundingClientRect();
        const mx = e.clientX - rect.left, my = e.clientY - rect.top;
        let best = null, bestD = 13;
        for (const pt of projectedPts) {{
          if (!pt.visible) continue;
          const d = Math.hypot(pt.sx - mx, pt.sy - my);
          if (d < bestD) {{ bestD = d; best = pt; }}
        }}
        if (best) {{
          mapSelIdx = best.idx;
          renderMap();
        }}
      }});
      canvas.addEventListener("wheel", e => {{
        e.preventDefault();
        camZoom = Math.max(0.45, Math.min(4.0, camZoom * (e.deltaY < 0 ? 1.12 : 0.9)));
        renderMap();
      }}, {{ passive: false }});
    }})();

    // ==================== TAB 3 : COMPARATEUR A vs B ====================
    let cmpA = DATA.global_stats.closest_pair[0] || 0;
    let cmpB = DATA.global_stats.closest_pair[1] || Math.min(1, N - 1);

    function highlightShared(textA, textB) {{
      const wordsB = new Set(
        (textB.toLowerCase().match(/[\\p{{L}}\\p{{N}}]{{4,}}/gu) || [])
      );
      return escapeHtml(textA).replace(/([\\p{{L}}\\p{{N}}]{{4,}})/gu, m =>
        wordsB.has(m.toLowerCase()) ? `<mark class="shared">${{m}}</mark>` : m
      );
    }}

    function renderCompare() {{
      const cA = CHUNKS[cmpA], cB = CHUNKS[cmpB];
      const vA = getVec(cmpA), vB = getVec(cmpB);

      let dot = 0, nA2 = 0, nB2 = 0;
      let posSum = 0, negSum = 0, posCnt = 0, negCnt = 0;
      const prod = new Float32Array(D);
      for (let i = 0; i < D; i++) {{
        const a = vA[i], b = vB[i];
        const p = a * b;
        prod[i] = p;
        dot += p;
        nA2 += a * a;
        nB2 += b * b;
        if (p >= 0) {{ posSum += p; posCnt++; }}
        else {{ negSum += p; negCnt++; }}
      }}
      const nA = Math.sqrt(nA2), nB = Math.sqrt(nB2);
      const cos = Math.max(-1, Math.min(1, dot / Math.max(nA * nB, 1e-12)));
      const dist = 1 - cos;
      const angleDeg = Math.acos(cos) * 180 / Math.PI;

      const gs = DATA.global_stats;
      let verdict = "Similaire";
      let verdictColor = "#38bdf8";
      if (cos >= gs.p99) {{ verdict = "Très proche (Top 1 %)"; verdictColor = "#22c55e"; }}
      else if (cos >= gs.p90) {{ verdict = "Proche (Top 10 %)"; verdictColor = "#4ade80"; }}
      else if (cos >= gs.median) {{ verdict = "Au-dessus de la médiane"; verdictColor = "#38bdf8"; }}
      else {{ verdict = "Éloigné (sous la médiane)"; verdictColor = "#f59e0b"; }}

      document.getElementById("c-math-strip").innerHTML = `
        <div>
          <div style="font-size:0.74rem; color:var(--muted);">Similarité cosinus (A · B / ‖A‖‖B‖)</div>
          <div class="score-big" style="color:${{verdictColor}}">${{cos.toFixed(4)}}</div>
        </div>
        <div>
          <div style="font-size:0.74rem; color:var(--muted);">Distance ChromaDB (1 − cos)</div>
          <div style="font-size:1.1rem; font-weight:700;">${{dist.toFixed(4)}}</div>
        </div>
        <div>
          <div style="font-size:0.74rem; color:var(--muted);">Angle géométrique θ</div>
          <div style="font-size:1.1rem; font-weight:700; color:var(--accent);">${{angleDeg.toFixed(1)}}°</div>
        </div>
        <div>
          <div style="font-size:0.74rem; color:var(--muted);">Position dans le corpus</div>
          <div style="font-size:0.9rem; font-weight:700; color:${{verdictColor}}">${{verdict}}</div>
        </div>
      `;

      document.getElementById("c-contrib-summary").innerHTML =
        `<span class="good">+${{posSum.toFixed(4)}}</span> sur ${{posCnt}} dims alignées · ` +
        `<span class="neg">${{negSum.toFixed(4)}}</span> sur ${{negCnt}} dims opposées → somme = <strong>${{dot.toFixed(4)}}</strong>`;

      drawCompareDiff(vA, vB, prod);
      drawAngleCanvas(cos, angleDeg, verdictColor);

      document.getElementById("c-title-a").textContent = `Chunk A : [#${{cA.idx}}] ${{cA.source}} — p.${{cA.page}} (${{cA.chunk_id}})`;
      document.getElementById("c-title-b").textContent = `Chunk B : [#${{cB.idx}}] ${{cB.source}} — p.${{cB.page}} (${{cB.chunk_id}})`;
      document.getElementById("c-text-a").innerHTML = highlightShared(cA.text, cB.text);
      document.getElementById("c-text-b").innerHTML = highlightShared(cB.text, cA.text);
    }}

    function drawCompareDiff(vA, vB, prod) {{
      const canvas = document.getElementById("c-diff-canvas");
      const {{ ctx, w, h }} = setupCanvas(canvas, 250);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const padL = 74, padR = 12;
      const pw = w - padL - padR;
      const nBins = Math.min(Math.floor(pw), 384);
      const step = D / nBins;

      const labels = [
        {{ y: 14, bh: 44, txt: "Vecteur A" }},
        {{ y: 70, bh: 44, txt: "Vecteur B" }},
        {{ y: 132, bh: 102, txt: "aᵢ × bᵢ" }},
      ];
      ctx.fillStyle = "#94a3b8";
      ctx.font = "11px monospace";
      for (const lb of labels) {{
        ctx.fillText(lb.txt, 8, lb.y + lb.bh / 2 + 4);
      }}

      // Calcul par tranche pour un rendu net
      const binA = new Float32Array(nBins);
      const binB = new Float32Array(nBins);
      const binP = new Float32Array(nBins);
      let maxAbsAB = 0.02, maxAbsP = 0.0005;

      for (let b = 0; b < nBins; b++) {{
        const s = Math.floor(b * step), e = Math.min(D, Math.floor((b + 1) * step));
        let sa = 0, sb = 0, sp = 0;
        for (let i = s; i < e; i++) {{ sa += vA[i]; sb += vB[i]; sp += prod[i]; }}
        const cnt = Math.max(1, e - s);
        binA[b] = sa / cnt;
        binB[b] = sb / cnt;
        binP[b] = sp; // somme des contributions sur la tranche
        maxAbsAB = Math.max(maxAbsAB, Math.abs(binA[b]), Math.abs(binB[b]));
        maxAbsP = Math.max(maxAbsP, Math.abs(binP[b]));
      }}

      const bw = pw / nBins;
      for (let b = 0; b < nBins; b++) {{
        const x = padL + b * bw;
        ctx.fillStyle = valToColor(binA[b], maxAbsAB);
        ctx.fillRect(x, 14, Math.ceil(bw), 44);
        ctx.fillStyle = valToColor(binB[b], maxAbsAB);
        ctx.fillRect(x, 70, Math.ceil(bw), 44);
      }}

      // Ligne zéro pour a_i * b_i
      const midY = 132 + 51;
      ctx.strokeStyle = "#334155";
      ctx.beginPath(); ctx.moveTo(padL, midY); ctx.lineTo(padL + pw, midY); ctx.stroke();

      for (let b = 0; b < nBins; b++) {{
        const x = padL + b * bw;
        const p = binP[b];
        const barH = (Math.abs(p) / maxAbsP) * 46;
        ctx.fillStyle = p >= 0 ? "#22c55e" : "#f43f5e";
        if (p >= 0) ctx.fillRect(x, midY - barH, Math.max(1, bw), barH);
        else ctx.fillRect(x, midY, Math.max(1, bw), barH);
      }}

      canvas._diffMeta = {{ padL, pw, nBins, step, vA, vB, prod }};
    }}

    document.getElementById("c-diff-canvas").addEventListener("mousemove", e => {{
      const meta = e.currentTarget._diffMeta;
      if (!meta) return;
      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left - meta.padL;
      if (x < 0 || x > meta.pw) return;
      const dim = Math.min(D - 1, Math.floor((x / meta.pw) * D));
      const a = meta.vA[dim], b = meta.vB[dim], p = meta.prod[dim];
      document.getElementById("c-diff-hover").innerHTML =
        `Dim <strong>#${{dim}}</strong> : a = ${{a.toFixed(5)}} · b = ${{b.toFixed(5)}} → a×b = ` +
        `<strong class="${{p >= 0 ? 'good' : 'neg'}}">${{p >= 0 ? '+' : ''}}${{p.toFixed(6)}}</strong>`;
    }});

    function drawAngleCanvas(cos, angleDeg, color) {{
      const canvas = document.getElementById("c-angle-canvas");
      const {{ ctx, w, h }} = setupCanvas(canvas, 250);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const cx = w * 0.44, cy = h * 0.62;
      const R = Math.min(w * 0.34, h * 0.52);

      // Cercle unité
      ctx.strokeStyle = "#334155";
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();

      // Axes
      ctx.strokeStyle = "rgba(51,65,85,0.6)";
      ctx.beginPath();
      ctx.moveTo(cx - R - 14, cy); ctx.lineTo(cx + R + 18, cy);
      ctx.moveTo(cx, cy - R - 14); ctx.lineTo(cx, cy + R + 14);
      ctx.stroke();

      const rad = Math.acos(cos);
      // Secteur angulaire
      ctx.fillStyle = "rgba(56,189,248,0.16)";
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, R * 0.42, -rad, 0);
      ctx.closePath();
      ctx.fill();

      // Projection cos(θ)
      const bx = cx + Math.cos(rad) * R;
      const by = cy - Math.sin(rad) * R;
      ctx.strokeStyle = "rgba(34,197,94,0.7)";
      ctx.setLineDash([4, 3]);
      ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(bx, cy); ctx.stroke();
      ctx.setLineDash([]);

      ctx.strokeStyle = "#22c55e";
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(bx, cy); ctx.stroke();

      // Vecteur A (horizontal)
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + R, cy); ctx.stroke();
      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 12px monospace";
      ctx.fillText("A (‖A‖=1)", cx + R + 8, cy + 4);

      // Vecteur B (à angle θ)
      ctx.strokeStyle = "#a855f7";
      ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(bx, by); ctx.stroke();
      ctx.fillStyle = "#a855f7";
      ctx.fillText("B (‖B‖=1)", bx + 6, by - 6);

      // Labels θ et cos(θ)
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "12px monospace";
      ctx.fillText(`θ = ${{angleDeg.toFixed(1)}}°`, cx + R * 0.46, cy - 10);
      ctx.fillStyle = color;
      ctx.fillText(`cos(θ) = ${{cos.toFixed(3)}}`, cx + 6, cy + 18);
    }}

    // ==================== TAB 4 : MATRICE & DISTRIBUTION ====================
    let matrixScale = "adapt";

    function renderMatrixTab() {{
      const gs = DATA.global_stats;
      document.getElementById("x-kpis").innerHTML = [
        ["Paires analysées", gs.pair_count.toLocaleString("fr-FR")],
        ["Min global", gs.min.toFixed(3)],
        ["Médiane (P50)", gs.median.toFixed(3)],
        ["Top 10 % (P90)", gs.p90.toFixed(3)],
        ["Top 1 % (P99)", gs.p99.toFixed(3)],
        ["Moy. même PDF", gs.mean_same_pdf !== null ? gs.mean_same_pdf.toFixed(3) : "—"],
        ["Moy. PDF différents", gs.mean_diff_pdf !== null ? gs.mean_diff_pdf.toFixed(3) : "—"],
      ].map(([l, v]) => `<div class="kpi"><div class="v">${{v}}</div><div class="l">${{l}}</div></div>`).join("");

      drawMatrixHeatmap();
      drawGlobalHistogram();
    }}

    function drawMatrixHeatmap() {{
      const canvas = document.getElementById("x-matrix-canvas");
      const {{ ctx, w, h }} = setupCanvas(canvas, 460);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const barW = 10;
      const pad = 16;
      const size = Math.min(w - pad * 2 - barW - 70, h - pad * 2 - barW);
      const ox = pad + barW + 4;
      const oy = pad + barW + 4;
      const cell = size / N;

      const lo = matrixScale === "adapt" ? Math.max(0, DATA.global_stats.min - 0.02) : 0.0;
      const hi = 1.0;

      // Barres de couleur PDF sur les bords haut & gauche
      for (let i = 0; i < N; i++) {{
        ctx.fillStyle = COLOR_MAP[CHUNKS[i].source];
        ctx.fillRect(ox + i * cell, pad, Math.ceil(cell), barW);
        ctx.fillRect(pad, oy + i * cell, barW, Math.ceil(cell));
      }}

      // Cellules N × N
      for (let i = 0; i < N; i++) {{
        for (let j = 0; j < N; j++) {{
          const s = getSim(i, j);
          const t = (s - lo) / Math.max(hi - lo, 1e-6);
          ctx.fillStyle = simToColor(t);
          ctx.fillRect(ox + j * cell, oy + i * cell, Math.ceil(cell), Math.ceil(cell));
        }}
      }}

      // Barre de légende à droite
      const lx = ox + size + 16;
      for (let y = 0; y < size; y++) {{
        const t = 1 - y / size;
        ctx.fillStyle = simToColor(t);
        ctx.fillRect(lx, oy + y, 14, 2);
      }}
      ctx.fillStyle = "#94a3b8";
      ctx.font = "11px monospace";
      ctx.fillText(hi.toFixed(2), lx + 18, oy + 9);
      ctx.fillText(((lo + hi) / 2).toFixed(2), lx + 18, oy + size / 2 + 4);
      ctx.fillText(lo.toFixed(2), lx + 18, oy + size);

      canvas._matMeta = {{ ox, oy, size, cell }};
    }}

    document.getElementById("x-matrix-canvas").addEventListener("mousemove", e => {{
      const meta = e.currentTarget._matMeta;
      if (!meta) return;
      const rect = e.currentTarget.getBoundingClientRect();
      const x = e.clientX - rect.left - meta.ox;
      const y = e.clientY - rect.top - meta.oy;
      const j = Math.floor(x / meta.cell);
      const i = Math.floor(y / meta.cell);
      if (i >= 0 && i < N && j >= 0 && j < N) {{
        const s = getSim(i, j);
        const ci = CHUNKS[i], cj = CHUNKS[j];
        document.getElementById("x-matrix-hover").innerHTML =
          `<strong>#${{i}}</strong> (${{escapeHtml(ci.chunk_id)}}) × <strong>#${{j}}</strong> (${{escapeHtml(cj.chunk_id)}}) → ` +
          `cos = <strong class="good">${{s.toFixed(4)}}</strong> (cliquer pour comparer)`;
      }}
    }});
    document.getElementById("x-matrix-canvas").addEventListener("click", e => {{
      const meta = e.currentTarget._matMeta;
      if (!meta) return;
      const rect = e.currentTarget.getBoundingClientRect();
      const j = Math.floor((e.clientX - rect.left - meta.ox) / meta.cell);
      const i = Math.floor((e.clientY - rect.top - meta.oy) / meta.cell);
      if (i >= 0 && i < N && j >= 0 && j < N) {{
        openInCompare(i, j);
      }}
    }});

    function drawGlobalHistogram() {{
      const canvas = document.getElementById("x-hist-canvas");
      const {{ ctx, w, h }} = setupCanvas(canvas, 360);
      ctx.fillStyle = "#070d19";
      ctx.fillRect(0, 0, w, h);

      const gs = DATA.global_stats;
      const bins = gs.hist_bins;
      const nB = gs.hist_same.length;
      const maxC = Math.max(...gs.hist_same, ...gs.hist_diff, 1);

      const padL = 46, padR = 16, padT = 22, padB = 34;
      const pw = w - padL - padR, ph = h - padT - padB;
      const bw = pw / nB;

      // Barres superposées semi-transparentes (PDF différents puis Même PDF)
      for (let b = 0; b < nB; b++) {{
        const hDiff = (gs.hist_diff[b] / maxC) * ph;
        ctx.fillStyle = "rgba(168,85,247,0.55)";
        ctx.fillRect(padL + b * bw + 1, padT + ph - hDiff, Math.max(1, bw - 2), hDiff);

        const hSame = (gs.hist_same[b] / maxC) * ph;
        ctx.fillStyle = "rgba(56,189,248,0.68)";
        ctx.fillRect(padL + b * bw + 1, padT + ph - hSame, Math.max(1, bw - 2), hSame);
      }}

      // Marqueurs P50 et P90
      const lo = bins[0], hi = bins[bins.length - 1];
      const markers = [
        {{ v: gs.median, lbl: `Médiane ${{gs.median.toFixed(2)}}`, col: "#f59e0b" }},
        {{ v: gs.p90, lbl: `P90 ${{gs.p90.toFixed(2)}}`, col: "#22c55e" }},
      ];
      ctx.font = "11px monospace";
      for (const mk of markers) {{
        const mx = padL + ((mk.v - lo) / Math.max(hi - lo, 1e-6)) * pw;
        ctx.strokeStyle = mk.col;
        ctx.setLineDash([4, 3]);
        ctx.beginPath(); ctx.moveTo(mx, padT); ctx.lineTo(mx, padT + ph); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = mk.col;
        ctx.fillText(mk.lbl, Math.min(w - 95, mx + 4), padT + 14);
      }}

      // Axes
      ctx.strokeStyle = "#334155";
      ctx.beginPath(); ctx.moveTo(padL, padT + ph); ctx.lineTo(padL + pw, padT + ph); ctx.stroke();
      ctx.fillStyle = "#94a3b8";
      ctx.textAlign = "center";
      for (let k = 0; k <= 4; k++) {{
        const val = lo + (k / 4) * (hi - lo);
        ctx.fillText(val.toFixed(2), padL + (k / 4) * pw, h - 10);
      }}
      ctx.textAlign = "right";
      ctx.fillText(String(maxC), padL - 6, padT + 10);
      ctx.fillText("0", padL - 6, padT + ph);

      document.getElementById("x-hist-note").innerHTML =
        `Sur ton corpus, la moitié des paires ont un cosinus inférieur à <strong>${{gs.median.toFixed(3)}}</strong>, ` +
        `et seulement 10 % dépassent <strong>${{gs.p90.toFixed(3)}}</strong>. ` +
        `Quand tu implémenteras l'étape 4 (<code>retrieve.py</code>), tu sauras ainsi immédiatement si un chunk retrouvé est vraiment proche !`;
    }}

    // ==================== WIRING & INIT ====================
    function init() {{
      renderHeader();

      // Selects Tab 1 & Tab 3
      const p1Sel = document.getElementById("p1-chunk-select");
      populateChunkSelect(p1Sel, p1Idx);
      p1Sel.addEventListener("change", () => {{ p1Idx = Number(p1Sel.value); renderTab1(); }});
      document.getElementById("p1-random-btn").addEventListener("click", () => {{
        p1Idx = Math.floor(Math.random() * N);
        p1Sel.value = String(p1Idx);
        renderTab1();
      }});
      document.getElementById("p1-to-map-btn").addEventListener("click", () => {{
        mapSelIdx = p1Idx;
        switchTab("map");
      }});

      // Tab 2 controls
      const mSrc = document.getElementById("m-source-filter");
      mSrc.innerHTML = '<option value="__all__">Tous les PDF</option>' +
        SOURCES.map(s => `<option value="${{escapeHtml(s)}}">${{escapeHtml(s)}} (${{DATA.meta.by_source[s]}})</option>`).join("");
      document.getElementById("m-legend").innerHTML = SOURCES.map(s =>
        `<span><span class="swatch" style="background:${{COLOR_MAP[s]}}"></span>${{escapeHtml(s)}}</span>`
      ).join("");
      mSrc.addEventListener("change", renderMap);
      document.getElementById("m-search").addEventListener("input", renderMap);
      document.getElementById("m-k-slider").addEventListener("input", e => {{
        mapK = Number(e.target.value);
        document.getElementById("m-k-val").textContent = String(mapK);
        renderMap();
      }});
      document.getElementById("m-mode-3d").addEventListener("click", () => {{
        mapMode = "3d";
        document.getElementById("m-mode-3d").classList.add("active");
        document.getElementById("m-mode-2d").classList.remove("active");
        renderMap();
      }});
      document.getElementById("m-mode-2d").addEventListener("click", () => {{
        mapMode = "2d";
        document.getElementById("m-mode-2d").classList.add("active");
        document.getElementById("m-mode-3d").classList.remove("active");
        renderMap();
      }});
      document.getElementById("m-reset-btn").addEventListener("click", () => {{
        camYaw = 0.65; camPitch = 0.38; camZoom = 1.0; panX = 0; panY = 0;
        renderMap();
      }});

      // Tab 3 controls
      const cA = document.getElementById("c-select-a");
      const cB = document.getElementById("c-select-b");
      populateChunkSelect(cA, cmpA);
      populateChunkSelect(cB, cmpB);
      cA.addEventListener("change", () => {{ cmpA = Number(cA.value); renderCompare(); }});
      cB.addEventListener("change", () => {{ cmpB = Number(cB.value); renderCompare(); }});
      document.getElementById("c-preset-closest").addEventListener("click", () => {{
        openInCompare(DATA.global_stats.closest_pair[0], DATA.global_stats.closest_pair[1]);
      }});
      document.getElementById("c-preset-farthest").addEventListener("click", () => {{
        openInCompare(DATA.global_stats.farthest_pair[0], DATA.global_stats.farthest_pair[1]);
      }});
      document.getElementById("c-preset-neighbor").addEventListener("click", () => {{
        const nbrs = CHUNKS[cmpA].neighbors;
        if (nbrs.length) openInCompare(cmpA, nbrs[0].idx);
      }});

      // Tab 4 controls
      document.getElementById("x-scale-adapt").addEventListener("click", () => {{
        matrixScale = "adapt";
        document.getElementById("x-scale-adapt").classList.add("active");
        document.getElementById("x-scale-abs").classList.remove("active");
        drawMatrixHeatmap();
      }});
      document.getElementById("x-scale-abs").addEventListener("click", () => {{
        matrixScale = "abs";
        document.getElementById("x-scale-abs").classList.add("active");
        document.getElementById("x-scale-adapt").classList.remove("active");
        drawMatrixHeatmap();
      }});

      window.addEventListener("resize", () => {{
        if (activeTab === "pipeline") renderTab1();
        else if (activeTab === "map") renderMap();
        else if (activeTab === "compare") renderCompare();
        else if (activeTab === "matrix") renderMatrixTab();
      }});

      renderTab1();
    }}

    init();
  </script>
</body>
</html>
"""


def generate_embeddings_explorer(
    settings: Settings | None = None,
    open_browser: bool = True,
) -> Path:
    """Lit ChromaDB et génère `reports/embeddings_explorer.html` sans appel API."""
    settings = settings or Settings()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    payload = build_explorer_payload(settings)
    html_content = _build_explorer_html(payload)
    out_path = REPORTS_DIR / "embeddings_explorer.html"
    out_path.write_text(html_content, encoding="utf-8")

    m = payload["meta"]
    print(
        f"Explorateur généré : {out_path} "
        f"({m['count']} vecteurs × {m['dim']} dims, PCA 3D = {sum(m['pca_explained_pct']):.1f}% variance)"
    )

    if open_browser:
        open_in_browser(out_path)

    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Génère l'explorateur visuel approfondi des embeddings depuis ChromaDB (sans appel API)."
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Ne pas ouvrir automatiquement le navigateur.",
    )
    args = parser.parse_args()
    generate_embeddings_explorer(open_browser=not args.no_open)


if __name__ == "__main__":
    main()
