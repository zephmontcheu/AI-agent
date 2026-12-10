"""Automated verification suite for the RAG SC26 learning dashboard (Milestone M4).

Covers:
1. 100% file & directory store inventory coverage against /home/zephm/Projects/AI-agent.
2. Pedagogical schema validation (validateAll + explicit §4.1/§6 rules) & JS syntax checks.
3. Offline-only asset hygiene & Safe-DOM / no-fetch static checks.
4. Headless Chrome CDP end-to-end verification across #coverage, #recall, levels/modes,
   and all 10 concepts (C01..C10) across Comprendre, Visualiser, and Tester / Pratiquer.
"""

from __future__ import annotations

import functools
import http.server
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = REPO_ROOT / "dashboard"

EXCLUDED_TOP_AND_SUBDIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".remember",
    ".playwright-mcp",
    ".vscode",
    ".agents",
    "dashboard",
}

EXCLUDED_EXACT_FILES = {
    ".env",
    "tests/test_dashboard.py",
}

DIR_STORES = {
    "reports/pages",
    "traces",
    "chroma_db",
}

EXPECTED_CONCEPT_IDS = [f"C{i:02d}" for i in range(1, 11)]
QUANTITATIVE_IDS = {"C03", "C04", "C06", "C08"}
PROCEDURE_IDS = {"C02", "C03", "C05", "C08"}


def _run_node_payload(js_snippet: str) -> dict:
    """Execute a Node script in REPO_ROOT and parse its JSON stdout."""
    proc = subprocess.run(
        ["node", "-e", js_snippet],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"Node command failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout)


def _load_dashboard_model_via_node() -> dict:
    script = """
    const schema = require("./dashboard/js/schema.js");
    require("./dashboard/js/inventory.js");
    require("./dashboard/js/data/concepts_part1.js");
    require("./dashboard/js/data/concepts_part2.js");
    const validation = schema.validateAll();
    const inventory = schema.getInventory();
    const concepts = schema.getConcepts();
    const conceptDetails = concepts.map((c) => ({
      id: c.id,
      status: c.status,
      nature: c.nature,
      repoFiles: c.repoFiles,
      coreBlockWordCounts: (c.coreBlocks || []).map((b) => schema.countWords(b.body)),
      glossaryLen: (c.glossary || []).length,
      hasWorkedExample: Boolean(c.workedExample && Array.isArray(c.workedExample.decisionPoints) && c.workedExample.decisionPoints.length > 0),
      analogyBreaksLen: (c.analogy && c.analogy.breaksAt ? c.analogy.breaksAt.length : 0),
      variedExamplesLen: (c.boundary && c.boundary.variedExamples ? c.boundary.variedExamples.length : 0),
      misconceptionsLen: (c.misconceptions || []).length,
      hasTradeoffs: Boolean(c.tradeoffs && c.tradeoffs.gained && c.tradeoffs.paid && c.tradeoffs.breaksOutsideBounds),
      hingeOptions: (c.quiz && c.quiz.hingeQuestion && c.quiz.hingeQuestion.options) || [],
      activeExercise: c.quiz ? c.quiz.activeExercise : null,
      spacedRecall: c.quiz ? c.quiz.spacedRecall : [],
    }));
    console.log(JSON.stringify({ validation, inventory, conceptDetails }));
    """
    return _run_node_payload(script)


def _collect_baseline_files_on_disk() -> list[str]:
    baseline_files: list[str] = []
    for path in sorted(REPO_ROOT.rglob("*")):
        rel = path.relative_to(REPO_ROOT).as_posix()
        parts = rel.split("/")
        if any(part in EXCLUDED_TOP_AND_SUBDIRS for part in parts):
            continue
        if rel in EXCLUDED_EXACT_FILES:
            continue
        if any(rel == ds or rel.startswith(ds + "/") for ds in DIR_STORES):
            continue
        if path.is_file():
            baseline_files.append(rel)
    return baseline_files


def test_dashboard_inventory_100_percent_coverage() -> None:
    payload = _load_dashboard_model_via_node()
    entries = payload["inventory"]["entries"]
    concept_details = payload["conceptDetails"]

    disk_files = _collect_baseline_files_on_disk()
    inv_file_entries = [e for e in entries if e["kind"] == "file"]
    inv_dir_entries = [e for e in entries if e["kind"] == "dir"]

    inv_file_paths = [e["path"] for e in inv_file_entries]
    assert len(inv_file_paths) == len(set(inv_file_paths)), "Duplicate file paths in inventory.js"

    missing_from_inventory = sorted(set(disk_files) - set(inv_file_paths))
    extra_in_inventory = sorted(set(inv_file_paths) - set(disk_files))
    assert not missing_from_inventory, f"Baseline files missing from inventory.js: {missing_from_inventory}"
    assert not extra_in_inventory, f"Inventory file entries missing on disk: {extra_in_inventory}"

    for entry in inv_file_entries:
        target = REPO_ROOT / entry["path"]
        assert target.is_file(), f"Inventory file entry does not exist on disk: {entry['path']}"
        assert entry["concepts"], f"Inventory entry has no mapped concepts: {entry['path']}"
        for cid in entry["concepts"]:
            assert cid in EXPECTED_CONCEPT_IDS, f"Invalid concept id {cid} for {entry['path']}"

    expected_dir_paths = {f"{d}/" for d in DIR_STORES}
    actual_dir_paths = {e["path"] for e in inv_dir_entries}
    assert actual_dir_paths == expected_dir_paths, (
        f"Directory stores mismatch: expected {sorted(expected_dir_paths)}, got {sorted(actual_dir_paths)}"
    )

    for entry in inv_dir_entries:
        dir_path = REPO_ROOT / entry["path"].rstrip("/")
        assert dir_path.is_dir(), f"Inventory dir entry is not a directory: {entry['path']}"
        files_inside = [p for p in dir_path.rglob("*") if p.is_file()]
        assert len(files_inside) >= 1, f"Inventory dir entry is empty: {entry['path']}"
        for cid in entry["concepts"]:
            assert cid in EXPECTED_CONCEPT_IDS, f"Invalid concept id {cid} for {entry['path']}"

    for concept in concept_details:
        assert concept["repoFiles"], f"{concept['id']} has empty repoFiles"
        for rf in concept["repoFiles"]:
            p = REPO_ROOT / rf.rstrip("/")
            assert p.exists(), f"{concept['id']}.repoFiles references missing path: {rf}"


def test_dashboard_schema_and_pedagogical_rules() -> None:
    js_files = sorted((DASHBOARD_DIR / "js").rglob("*.js"))
    assert len(js_files) >= 8, "Expected all dashboard JS files to exist"
    for js_file in js_files:
        res = subprocess.run(
            ["node", "--check", str(js_file)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        assert res.returncode == 0, f"Syntax error in {js_file}: {res.stderr}"

    payload = _load_dashboard_model_via_node()
    validation = payload["validation"]
    assert validation["valid"] is True, f"validateAll() failed: {validation['errors']}"
    assert validation["errors"] == []

    concepts = {c["id"]: c for c in payload["conceptDetails"]}
    assert list(concepts.keys()) == EXPECTED_CONCEPT_IDS

    for cid in EXPECTED_CONCEPT_IDS:
        c = concepts[cid]
        if cid == "C10":
            assert c["status"] == "roadmap"
        else:
            assert c["status"] == "implemented"

        assert c["coreBlockWordCounts"], f"{cid} has no coreBlocks"
        for idx, wc in enumerate(c["coreBlockWordCounts"]):
            assert 0 < wc <= 200, f"{cid}.coreBlocks[{idx}] word count {wc} exceeds 200"

        assert c["glossaryLen"] >= 1, f"{cid} glossary must be non-empty"
        assert c["hasTradeoffs"] is True, f"{cid} missing tradeoffs fields"
        assert c["variedExamplesLen"] == 2, f"{cid} must have exactly 2 variedExamples"
        assert c["misconceptionsLen"] >= 2, f"{cid} must have >= 2 misconceptions"
        assert c["analogyBreaksLen"] >= 2, f"{cid} analogy must have >= 2 breaksAt limits"

        if cid in PROCEDURE_IDS:
            assert c["nature"] == "procédure"
            assert c["hasWorkedExample"] is True, f"{cid} (procédure) must have workedExample.decisionPoints"

        sr = c["spacedRecall"]
        assert 3 <= len(sr) <= 4, f"{cid} spacedRecall must have 3-4 items"
        assert any(card.get("isBoundary") is True for card in sr), f"{cid} spacedRecall needs isBoundary: true"

        hq_opts = c["hingeOptions"]
        assert len(hq_opts) >= 2
        for opt in hq_opts:
            assert opt.get("misconceptionTag"), f"{cid} hinge option missing misconceptionTag"
            assert opt.get("feedback"), f"{cid} hinge option missing feedback"

        ae = c["activeExercise"]
        assert ae is not None
        assert len(ae.get("hints", [])) == 2, f"{cid} activeExercise must have exactly 2 hints"

        if cid in QUANTITATIVE_IDS:
            assert ae["type"] == "calculation", f"{cid} must use calculation exercise"
            assert len(ae.get("magnitudeOptions", [])) >= 2
            assert isinstance(ae.get("expectedNumber"), (int, float))
            assert isinstance(ae.get("tolerance"), (int, float)) and ae["tolerance"] >= 0
        elif ae["type"] == "parsons":
            item_ids = {it["id"] for it in ae["items"]}
            assert ae["distractorId"] in item_ids, f"{cid} distractorId must be in items"
            assert ae["distractorId"] not in ae["correctOrder"], f"{cid} distractorId must NOT be in correctOrder"


def test_dashboard_offline_and_safe_dom() -> None:
    index_html = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
    styles_css = (DASHBOARD_DIR / "styles.css").read_text(encoding="utf-8")

    external_url_re = re.compile(r"https?://", re.IGNORECASE)
    assert not external_url_re.search(index_html), "External http(s) URL found in dashboard/index.html"
    assert not external_url_re.search(styles_css), "External http(s) URL found in dashboard/styles.css"

    forbidden_js_tokens = (
        "innerHTML",
        "outerHTML",
        "document.write",
        "insertAdjacentHTML",
        "fetch(",
        "XMLHttpRequest",
        "eval(",
        "new Function(",
    )
    for js_file in sorted((DASHBOARD_DIR / "js").rglob("*.js")):
        content = js_file.read_text(encoding="utf-8")
        for token in forbidden_js_tokens:
            assert token not in content, f"Forbidden token {token!r} found in {js_file.relative_to(REPO_ROOT)}"


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _wait_for_cdp_page_ws(debug_port: int, timeout_s: float = 15.0) -> str:
    deadline = time.monotonic() + timeout_s
    url = f"http://127.0.0.1:{debug_port}/json/list"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with opener.open(url, timeout=2.0) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
            for target in targets:
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return target["webSocketDebuggerUrl"]
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.15)
    raise TimeoutError(f"Timed out waiting for Chrome CDP page target on port {debug_port}: {last_err}")


def _wait_for_chrome_debug_port(user_data_dir: Path, proc: subprocess.Popen, timeout_s: float = 15.0) -> int:
    deadline = time.monotonic() + timeout_s
    port_file = user_data_dir / "DevToolsActivePort"
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            stderr_out = proc.stderr.read() if proc.stderr else ""
            raise RuntimeError(f"Chrome exited early with code {proc.returncode}: {stderr_out}")
        if port_file.exists():
            lines = port_file.read_text(encoding="utf-8").strip().splitlines()
            if lines and lines[0].isdigit():
                return int(lines[0])
        time.sleep(0.1)
    raise TimeoutError("Timed out waiting for Chrome DevToolsActivePort")


def test_dashboard_headless_browser_e2e(tmp_path: Path) -> None:
    chrome_bin = Path("/usr/bin/google-chrome")
    if not chrome_bin.exists():
        pytest.skip("/usr/bin/google-chrome not available")

    handler = functools.partial(_QuietHTTPHandler, directory=str(DASHBOARD_DIR))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    http_port = httpd.server_address[1]
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()

    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"}
    }
    clean_env["NO_PROXY"] = "127.0.0.1,localhost"

    chrome_profile = tmp_path / "chrome_profile"
    chrome_profile.mkdir(parents=True, exist_ok=True)
    chrome_proc = subprocess.Popen(
        [
            str(chrome_bin),
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--no-proxy-server",
            "--remote-debugging-port=0",
            f"--user-data-dir={chrome_profile}",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        env=clean_env,
    )

    cdp_script = tmp_path / "cdp_e2e.mjs"
    cdp_script.write_text(
        r"""
import assert from "node:assert/strict";

const wsUrl = process.argv[2];
const appUrl = process.argv[3];

class CDPClient {
  constructor(url) {
    this.ws = new WebSocket(url);
    this.nextId = 1;
    this.pending = new Map();
    this.handlers = new Map();
    this.openPromise = new Promise((resolve, reject) => {
      this.ws.addEventListener("open", () => resolve());
      this.ws.addEventListener("error", (err) => reject(new Error("WebSocket error: " + (err.message || "unknown"))));
    });
    this.ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id !== undefined) {
        const entry = this.pending.get(msg.id);
        if (entry) {
          this.pending.delete(msg.id);
          clearTimeout(entry.timer);
          if (msg.error) {
            entry.reject(new Error(`CDP error ${msg.error.code}: ${msg.error.message}`));
          } else {
            entry.resolve(msg.result);
          }
        }
      } else if (msg.method) {
        const list = this.handlers.get(msg.method) || [];
        for (const fn of list) fn(msg.params || {});
      }
    });
  }

  async connect() {
    await Promise.race([
      this.openPromise,
      new Promise((_, reject) => setTimeout(() => reject(new Error("CDP connect timeout")), 10000)),
    ]);
  }

  on(method, fn) {
    if (!this.handlers.has(method)) this.handlers.set(method, []);
    this.handlers.get(method).push(fn);
  }

  send(method, params = {}, timeoutMs = 10000) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`CDP command timeout (${timeoutMs}ms): ${method}`));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression) {
    const res = await this.send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (res.exceptionDetails) {
      throw new Error("Page evaluate exception: " + JSON.stringify(res.exceptionDetails));
    }
    return res.result ? res.result.value : undefined;
  }

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

async function dispatchArrowRight(cdp) {
  await cdp.send("Input.dispatchKeyEvent", {
    type: "rawKeyDown",
    key: "ArrowRight",
    code: "ArrowRight",
    windowsVirtualKeyCode: 39,
    nativeVirtualKeyCode: 39,
  });
  await cdp.send("Input.dispatchKeyEvent", {
    type: "keyUp",
    key: "ArrowRight",
    code: "ArrowRight",
    windowsVirtualKeyCode: 39,
    nativeVirtualKeyCode: 39,
  });
}

async function waitFor(fn, label, timeoutMs = 8000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const val = await fn();
    if (val) return val;
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error("Timed out waiting for: " + label);
}

const cdp = new CDPClient(wsUrl);
await cdp.connect();

const consoleErrors = [];
const pageExceptions = [];
const failedRequests = [];

cdp.on("Runtime.consoleAPICalled", (params) => {
  if (params.type === "error") {
    consoleErrors.push(JSON.stringify(params.args || params));
  }
});
cdp.on("Runtime.exceptionThrown", (params) => {
  pageExceptions.push(JSON.stringify(params.exceptionDetails || params));
});
cdp.on("Network.responseReceived", (params) => {
  if (params.response && params.response.status >= 400) {
    failedRequests.push(`${params.response.status} ${params.response.url}`);
  }
});
cdp.on("Network.loadingFailed", (params) => {
  if (!params.canceled) {
    failedRequests.push(`loadingFailed: ${params.errorText} (${params.type})`);
  }
});

try {
  await cdp.send("Runtime.enable");
  await cdp.send("Page.enable");
  await cdp.send("Network.enable");
  await cdp.send("DOM.enable");

  let loadFired = false;
  cdp.on("Page.loadEventFired", () => {
    loadFired = true;
  });

  await cdp.send("Page.navigate", { url: appUrl });
  await waitFor(async () => loadFired, "Page.loadEventFired");
  await waitFor(
    () => cdp.evaluate("Boolean(document.querySelector('#stage .concept-header'))"),
    "initial concept header render"
  );

  // 1. Verify #coverage view renders all inventory entries
  await cdp.evaluate("document.querySelector('[data-nav-hash=\"#coverage\"]').click()");
  await waitFor(
    () => cdp.evaluate("Boolean(document.querySelector('[data-testid=\"coverage-table\"] tbody tr'))"),
    "#coverage table"
  );
  const coverageCheck = await cdp.evaluate(`(() => {
    const expected = window.RAGDashboard.getInventory().entries.map((e) => e.path);
    const rows = Array.from(document.querySelectorAll('[data-testid="coverage-table"] tbody tr'));
    const renderedPaths = rows.map((tr) => tr.querySelector('.code-chip')?.textContent?.trim());
    const missing = expected.filter((p) => !renderedPaths.includes(p));
    return { expectedCount: expected.length, renderedCount: renderedPaths.length, missing };
  })()`);
  assert.equal(coverageCheck.renderedCount, coverageCheck.expectedCount);
  assert.deepEqual(coverageCheck.missing, []);
  await cdp.evaluate(`(() => {
    const inp = document.querySelector('input[type="search"]');
    inp.value = 'chunking.py';
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  })()`);
  assert.equal(
    await cdp.evaluate("document.querySelectorAll('[data-testid=\"coverage-table\"] tbody tr').length"),
    1
  );
  await cdp.evaluate(`(() => {
    const inp = document.querySelector('input[type="search"]');
    inp.value = '';
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  })()`);

  // 2. Verify #recall view renders 4-line recaps & session review filter
  await cdp.evaluate("document.querySelector('[data-nav-hash=\"#recall\"]').click()");
  await waitFor(
    () => cdp.evaluate("document.querySelectorAll('[data-recall-concept]').length === 10"),
    "#recall 10 cards"
  );
  const recallCheck = await cdp.evaluate(`(() => {
    const cards = document.querySelectorAll('[data-recall-concept]');
    const cells = document.querySelectorAll('.recall-summary-cell');
    return { cards: cards.length, cells: cells.length };
  })()`);
  assert.equal(recallCheck.cards, 10);
  assert.equal(recallCheck.cells, 40);

  // Filter "review" initially shows 0, then mark C01 as review and filter shows 1
  await cdp.evaluate("document.querySelector('[data-recall-filter=\"review\"]').click()");
  const emptyFiltered = await cdp.evaluate("document.querySelectorAll('[data-recall-concept]').length");
  assert.equal(emptyFiltered, 0);
  await cdp.evaluate("document.querySelector('[data-recall-filter=\"ALL\"]').click()");
  await cdp.evaluate("document.querySelector('[data-recall-concept=\"C01\"] button').click()");
  await cdp.evaluate("document.querySelector('[data-recall-filter=\"review\"]').click()");
  const oneReview = await cdp.evaluate("document.querySelectorAll('[data-recall-concept]').length");
  assert.equal(oneReview, 1);
  await cdp.evaluate("document.querySelector('[data-recall-filter=\"ALL\"]').click()");

  // 3. Verify Niveau selector & Guided vs Review mode toggle on C01
  await cdp.evaluate("document.getElementById('reset-session-btn').click()");
  await cdp.evaluate("document.querySelector('[data-nav-concept=\"C01\"]').click()");
  await waitFor(
    () => cdp.evaluate("Boolean(document.querySelector('[data-testid=\"prediction-step\"]'))"),
    "C01 prediction step"
  );
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"core-blocks-section\"]'))"), false);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"locked-hint\"]'))"), true);

  // Toggle Mode Révision / Tout afficher
  await cdp.evaluate("document.querySelector('[data-reading-mode=\"review\"]').click()");
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"observation-reveal\"]'))"), true);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"core-blocks-section\"]'))"), true);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"analogy-section\"]'))"), true);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"boundary-tradeoffs-section\"]'))"), true);

  // Toggle back to Guided Mode
  await cdp.evaluate("document.querySelector('[data-reading-mode=\"guided\"]').click()");
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"core-blocks-section\"]'))"), false);

  // Test Niveau selector: Intermédiaire & Avancé & back to Novice
  await cdp.evaluate(`(() => {
    const sel = document.getElementById('level-select');
    sel.value = 'Intermédiaire';
    sel.dispatchEvent(new Event('change', { bubbles: true }));
  })()`);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"locked-hint\"]'))"), true);

  await cdp.evaluate(`(() => {
    const sel = document.getElementById('level-select');
    sel.value = 'Avancé';
    sel.dispatchEvent(new Event('change', { bubbles: true }));
  })()`);
  assert.equal(await cdp.evaluate("document.getElementById('stage').textContent.includes('Synthèse expert')"), true);
  assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"boundary-tradeoffs-section\"]'))"), true);

  await cdp.evaluate("document.getElementById('reset-session-btn').click()");

  // 4. Loop through ALL 10 concepts (C01..C10)
  for (let i = 1; i <= 10; i++) {
    const cid = "C" + String(i).padStart(2, "0");
    await cdp.evaluate(`document.querySelector('[data-nav-concept="${cid}"]').click()`);
    await waitFor(
      () => cdp.evaluate(`document.querySelector('#stage .concept-header')?.textContent.includes('${cid}')`),
      `navigate to ${cid}`
    );

    // Ensure Guided mode & Comprendre tab
    assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"core-blocks-section\"]'))"), false);
    await cdp.evaluate(`(() => {
      const ta = document.getElementById('pred-justif-${cid}');
      if (ta) {
        ta.value = 'Hypothèse de test ${cid}';
        ta.dispatchEvent(new Event('input', { bubbles: true }));
      }
      document.querySelector('[data-prediction-option]').click();
    })()`);

    await waitFor(
      () => cdp.evaluate("Boolean(document.querySelector('[data-testid=\"observation-reveal\"]'))"),
      `${cid} observation reveal`
    );
    assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"core-blocks-section\"]'))"), true);

    // Unlock remaining blocks until analogy and boundary appear
    for (let step = 0; step < 8; step++) {
      const hasNext = await cdp.evaluate("Boolean(document.querySelector('[data-action=\"next-step\"]'))");
      if (!hasNext) break;
      await cdp.evaluate("document.querySelector('[data-action=\"next-step\"]').click()");
    }
    await waitFor(
      () => cdp.evaluate("Boolean(document.querySelector('[data-testid=\"analogy-section\"]'))"),
      `${cid} analogy section`
    );
    assert.equal(await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"boundary-tradeoffs-section\"]'))"), true);

    // Check analogy question
    await cdp.evaluate("document.querySelector('[data-analogy-option]').click()");
    assert.equal(
      await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"analogy-section\"] .feedback-banner.is-ok, [data-testid=\"analogy-section\"] .feedback-banner.is-error'))"),
      true
    );

    // Switch to Visualiser tab
    await cdp.evaluate("document.querySelector('[data-tab=\"visualiser\"]').click()");
    await waitFor(
      () => cdp.evaluate(`Boolean(document.getElementById('viz-mount-${cid}'))`),
      `${cid} visualizer mount`
    );
    const vizBox = await cdp.evaluate(`(() => {
      const root = document.getElementById('viz-mount-${cid}');
      const visual = root.querySelector('svg, canvas') || root;
      const rect = visual.getBoundingClientRect();
      return { width: rect.width, height: rect.height, hasChild: root.children.length > 0, hasControl: Boolean(root.querySelector('input, select, button')) };
    })()`);
    assert.equal(vizBox.hasChild, true, `${cid} visualizer mounted empty`);
    assert.equal(vizBox.hasControl, true, `${cid} visualizer missing interactive control`);
    assert.ok(vizBox.width > 0 && vizBox.height > 0, `${cid} visualizer bounding box zero: ${JSON.stringify(vizBox)}`);

    // Regression: keyboard focus retention on range sliders (viz-c03, viz-c06) & text inputs (viz-c08, viz-c09)
    if (cid === "C03" || cid === "C06") {
      const sliderId = cid === "C03" ? "c03-size" : "c06-topk-slider";
      const sliderBefore = await cdp.evaluate(`(() => {
        const s = document.getElementById('${sliderId}');
        s.focus();
        return { val: Number(s.value), step: Number(s.step || 1), active: document.activeElement?.id };
      })()`);
      assert.equal(sliderBefore.active, sliderId, `${cid} slider focus failed`);
      await dispatchArrowRight(cdp);
      assert.equal(await cdp.evaluate("document.activeElement?.id"), sliderId, `${cid} slider lost focus after 1st ArrowRight`);
      await dispatchArrowRight(cdp);
      const sliderAfter = await cdp.evaluate(`(() => ({
        val: Number(document.getElementById('${sliderId}')?.value),
        active: document.activeElement?.id,
      }))()`);
      assert.equal(sliderAfter.active, sliderId, `${cid} slider lost focus after 2nd ArrowRight`);
      assert.equal(sliderAfter.val, sliderBefore.val + 2 * sliderBefore.step, `${cid} slider did not increment twice`);
    } else if (cid === "C08" || cid === "C09") {
      const inputId = cid === "C08" ? "c08-citation-input" : "c09-xss-input";
      const beforeText = await cdp.evaluate(`(() => {
        const inp = document.getElementById('${inputId}');
        inp.focus();
        inp.setSelectionRange(inp.value.length, inp.value.length);
        return inp.value;
      })()`);
      assert.equal(await cdp.evaluate("document.activeElement?.id"), inputId, `${cid} text input focus failed`);
      await cdp.send("Input.insertText", { text: "A" });
      assert.equal(await cdp.evaluate("document.activeElement?.id"), inputId, `${cid} text input lost focus after 'A'`);
      await cdp.send("Input.insertText", { text: "B" });
      const afterInput = await cdp.evaluate(`(() => ({
        val: document.getElementById('${inputId}')?.value,
        active: document.activeElement?.id,
      }))()`);
      assert.equal(afterInput.active, inputId, `${cid} text input lost focus after 'B'`);
      assert.equal(afterInput.val, beforeText + "AB", `${cid} text input did not retain 'AB'`);
    } else {
      await cdp.evaluate(`(() => {
        const root = document.getElementById('viz-mount-${cid}');
        const ctrl = root.querySelector('input, select, button');
        if (ctrl) {
          if (ctrl.tagName === 'INPUT') {
            if (ctrl.type === 'range') {
              const min = Number(ctrl.min || 0);
              const max = Number(ctrl.max || 100);
              const cur = Number(ctrl.value || min);
              ctrl.value = String(cur === min ? max : min);
            } else if (ctrl.type === 'checkbox') {
              ctrl.checked = !ctrl.checked;
            } else {
              ctrl.value = 'test';
            }
            ctrl.dispatchEvent(new Event('input', { bubbles: true }));
            ctrl.dispatchEvent(new Event('change', { bubbles: true }));
          } else if (ctrl.tagName === 'SELECT' && ctrl.options.length > 1) {
            ctrl.selectedIndex = (ctrl.selectedIndex + 1) % ctrl.options.length;
            ctrl.dispatchEvent(new Event('change', { bubbles: true }));
          } else {
            ctrl.click();
          }
        }
      })()`);
    }

    // Switch to Tester / Pratiquer tab
    await cdp.evaluate("document.querySelector('[data-tab=\"tester\"]').click()");
    await waitFor(
      () => cdp.evaluate("Boolean(document.querySelector('[data-testid=\"hinge-section\"]'))"),
      `${cid} tester tab`
    );

    // Hinge QCM
    await cdp.evaluate("document.querySelector('[data-testid=\"hinge-section\"] [data-option-id]').click()");
    assert.equal(
      await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"hinge-section\"] .feedback-banner'))"),
      true
    );

    // Active Exercise (calculation | parsons | primm)
    const exType = await cdp.evaluate(`window.RAGDashboard.getConcept('${cid}').quiz.activeExercise.type`);
    if (exType === "calculation") {
      await cdp.evaluate("document.querySelector('[data-magnitude-id]').click()");
      await waitFor(
        () => cdp.evaluate("Boolean(document.querySelector('input.number-input'))"),
        `${cid} numeric input`
      );
      await cdp.evaluate(`(() => {
        const expected = window.RAGDashboard.getConcept('${cid}').quiz.activeExercise.expectedNumber;
        const inp = document.querySelector('input.number-input');
        inp.value = String(expected);
        inp.dispatchEvent(new Event('input', { bubbles: true }));
        document.querySelector('[data-action="check-calculation"]').click();
      })()`);
      assert.equal(
        await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"active-exercise-section\"] .feedback-banner.is-ok'))"),
        true
      );
      await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]')?.click()");
      assert.equal(
        await cdp.evaluate("document.querySelector('[data-testid=\"active-exercise-section\"]').textContent.includes('Indice 1 :')"),
        true
      );
    } else if (exType === "parsons") {
      await cdp.evaluate(`(() => {
        const ae = window.RAGDashboard.getConcept('${cid}').quiz.activeExercise;
        for (const itemId of ae.correctOrder) {
          document.querySelector('[data-parsons-add="' + itemId + '"]').click();
        }
        document.querySelector('[data-action="check-parsons"]').click();
      })()`);
      const parsonsOk = await cdp.evaluate(`(() => {
        const ae = window.RAGDashboard.getConcept('${cid}').quiz.activeExercise;
        const poolHasDistractor = Boolean(document.querySelector('[data-zone="pool"] [data-item-id="' + ae.distractorId + '"]'));
        const okBanner = Boolean(document.querySelector('[data-testid="active-exercise-section"] .feedback-banner.is-ok'));
        return poolHasDistractor && okBanner;
      })()`);
      assert.equal(parsonsOk, true, `${cid} parsons validation failed`);
      await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]')?.click()");
      assert.equal(
        await cdp.evaluate("document.querySelector('[data-testid=\"active-exercise-section\"]').textContent.includes('Indice 1 :')"),
        true
      );
    } else if (exType === "primm") {
      if (cid === "C02") {
        const hint1Text = await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]')?.textContent?.trim()");
        assert.equal(hint1Text, "Indice 1/2", "C02 PRIMM missing Indice 1/2 button");
        await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]').click()");
        assert.equal(
          await cdp.evaluate("document.querySelector('[data-testid=\"active-exercise-section\"]').textContent.includes('Indice 1 :')"),
          true
        );
        const hint2Text = await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]')?.textContent?.trim()");
        assert.equal(hint2Text, "Indice 2/2", "C02 PRIMM missing Indice 2/2 button");
        await cdp.evaluate("document.querySelector('[data-action=\"reveal-hint\"]').click()");
        assert.equal(
          await cdp.evaluate("document.querySelector('[data-testid=\"active-exercise-section\"]').textContent.includes('Indice 2 :')"),
          true
        );
        assert.equal(
          await cdp.evaluate("Boolean(document.querySelector('[data-action=\"reveal-solution\"]'))"),
          true,
          "C02 PRIMM missing trace reveal button after 2 hints"
        );
      }
      await cdp.evaluate("document.querySelector('[data-primm-option]').click()");
      await waitFor(
        () => cdp.evaluate("Boolean(document.querySelector('[data-action=\"primm-unlock-modify\"]'))"),
        `${cid} primm run/investigate`
      );
      await cdp.evaluate("document.querySelector('[data-action=\"primm-unlock-modify\"]').click()");
      assert.equal(
        await cdp.evaluate("Boolean(document.querySelector('[data-action=\"jump-to-visualizer\"]'))"),
        true
      );
    }

    // Spaced recall reveal
    await cdp.evaluate("document.querySelector('[data-reveal-recall=\"0\"]').click()");
    assert.equal(
      await cdp.evaluate("Boolean(document.querySelector('[data-testid=\"spaced-recall-section\"] .feedback-banner.is-ok'))"),
      true
    );
  }

  const progressText = await cdp.evaluate("document.getElementById('session-progress').textContent.trim()");
  assert.equal(progressText, "Session : 10/10 explorés");

  assert.deepEqual(consoleErrors, [], "Console errors: " + consoleErrors.join("; "));
  assert.deepEqual(pageExceptions, [], "Page exceptions: " + pageExceptions.join("; "));
  assert.deepEqual(failedRequests, [], "Failed requests: " + failedRequests.join("; "));
} finally {
  cdp.close();
}
""",
        encoding="utf-8",
    )

    try:
        debug_port = _wait_for_chrome_debug_port(chrome_profile, chrome_proc, timeout_s=15.0)
        ws_url = _wait_for_cdp_page_ws(debug_port, timeout_s=15.0)
        app_url = f"http://127.0.0.1:{http_port}/index.html"

        res = subprocess.run(
            ["node", str(cdp_script), ws_url, app_url],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
            env=clean_env,
        )
        assert res.returncode == 0, f"CDP E2E test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            chrome_proc.kill()
            chrome_proc.wait(timeout=5)
        if chrome_proc.stderr:
            chrome_proc.stderr.close()
        httpd.shutdown()
        httpd.server_close()
