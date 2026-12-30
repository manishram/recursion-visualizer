"""Self-contained interactive HTML/CSS/SVG recursion visualizer renderer."""

from __future__ import annotations

import json
import os
import webbrowser
from typing import Any, Dict, Optional


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__PAGE_TITLE__</title>
<style>
  :root {
    --bg: #0b0f17;
    --bg-grid: #141b29;
    --surface: #131a27;
    --surface-2: #192233;
    --surface-3: #1f2b40;
    --border: #2a3750;
    --border-strong: #3b4d6e;
    --text: #e6edf7;
    --text-dim: #92a4c0;
    --text-muted: #627491;
    --blue: #58a6ff;
    --cyan: #39d0d8;
    --emerald: #3fb950;
    --amber: #e3b341;
    --rose: #f85149;
    --violet: #bc8cff;
    --code-kw: #ff7b72;
    --code-fn: #d2a8ff;
    --code-str: #a5d6ff;
    --code-num: #79c0ff;
    --code-cmt: #6e7f9c;
    --code-self: #ffa657;
    --font-sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    --font-mono: "JetBrains Mono", "Fira Code", "Cascadia Code", Consolas, monospace;
  }

  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100vh;
    background: var(--bg);
    color: var(--text);
    font-family: var(--font-sans);
    overflow: hidden;
    user-select: none;
    display: flex;
    flex-direction: column;
  }

  /* Top Toolbar */
  .topbar {
    flex-shrink: 0;
    background: rgba(15, 21, 33, 0.96);
    border-bottom: 1px solid var(--border);
    backdrop-filter: blur(10px);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    padding: 7px 14px;
    z-index: 40;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 700;
    font-size: 13px;
    color: var(--text);
    white-space: nowrap;
    max-width: 195px;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .brand-dot {
    width: 9px; height: 9px; border-radius: 50%;
    background: linear-gradient(135deg, var(--cyan), var(--violet));
    box-shadow: 0 0 10px rgba(57, 208, 216, 0.7);
    flex-shrink: 0;
  }

  .pill-group {
    display: inline-flex;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 2px;
    gap: 2px;
  }
  .btn {
    appearance: none;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text);
    font-family: var(--font-sans);
    font-size: 12px;
    font-weight: 500;
    padding: 5px 9px;
    border-radius: 6px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    transition: background 0.14s, border-color 0.14s, color 0.14s;
    white-space: nowrap;
  }
  .btn:hover:not(:disabled) {
    background: var(--surface-3);
    border-color: var(--border-strong);
  }
  .btn:disabled { opacity: 0.4; cursor: default; }
  .btn.tab { border: none; background: transparent; color: var(--text-dim); padding: 4px 10px; }
  .btn.tab.active {
    background: var(--blue);
    color: #08111e;
    font-weight: 600;
  }
  .btn.primary {
    background: rgba(88, 166, 255, 0.16);
    border-color: rgba(88, 166, 255, 0.45);
    color: var(--blue);
  }
  .btn.active-toggle {
    background: rgba(188, 140, 255, 0.18);
    border-color: rgba(188, 140, 255, 0.5);
    color: var(--violet);
  }

  .sep { width: 1px; height: 22px; background: var(--border); flex-shrink: 0; }

  .step-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
  }
  .step-slider {
    width: 86px;
    accent-color: var(--blue);
    cursor: pointer;
  }
  .step-counter {
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--text-dim);
    min-width: 64px;
    text-align: center;
  }

  .search-box {
    background: var(--surface);
    border: 1px solid var(--border);
    color: var(--text);
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 12px;
    width: 125px;
    outline: none;
  }
  .search-box:focus { border-color: var(--blue); }

  .stats-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: var(--text-dim);
  }
  .stat-chip {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 2px 7px;
    font-family: var(--font-mono);
    white-space: nowrap;
  }
  .stat-chip.result {
    border-color: rgba(63, 185, 80, 0.45);
    color: var(--emerald);
    background: rgba(63, 185, 80, 0.1);
    max-width: 240px;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Narrative & Stats Subbar */
  .subbar {
    flex-shrink: 0;
    background: rgba(13, 18, 29, 0.94);
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 6px 12px;
    padding: 5px 14px;
    font-size: 12px;
    z-index: 35;
  }
  .subbar-left {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 200px;
    flex: 1;
  }
  .narrative {
    color: var(--text);
    font-family: var(--font-mono);
    font-size: 11.5px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    flex: 1;
    min-width: 0;
  }
  .legend {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 11px;
    color: var(--text-dim);
    flex-shrink: 0;
  }
  .legend-item { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
  .leg-line { width: 14px; height: 2.5px; border-radius: 2px; }
  .leg-call { background: var(--blue); }
  .leg-ret { background: var(--emerald); border-top: 2px dashed var(--emerald); height: 0; }
  .leg-cache { background: var(--violet); }

  .warn-banner {
    background: rgba(227, 179, 65, 0.16);
    border: 1px solid rgba(227, 179, 65, 0.45);
    color: var(--amber);
    padding: 2px 8px;
    border-radius: 5px;
    font-size: 11px;
    white-space: nowrap;
  }

  /* Main Workspace & Canvas */
  .workspace {
    flex: 1;
    min-height: 0;
    display: flex;
    position: relative;
    overflow: hidden;
  }
  .viewport {
    flex: 1;
    min-width: 0;
    height: 100%;
    position: relative;
    overflow: hidden;
    cursor: grab;
    background-color: var(--bg);
    background-image:
      radial-gradient(circle at 1px 1px, rgba(146, 164, 192, 0.14) 1px, transparent 0);
    background-size: 24px 24px;
  }
  .viewport.panning { cursor: grabbing; }

  .world {
    position: absolute;
    top: 0; left: 0;
    transform-origin: 0 0;
    will-change: transform;
  }

  .edge-svg {
    position: absolute;
    top: 0; left: 0;
    overflow: visible;
    pointer-events: none;
    z-index: 5;
  }
  .edge-svg .interactive-hit { pointer-events: stroke; cursor: pointer; }

  .edge-path {
    fill: none;
    stroke-linecap: round;
    transition: opacity 0.16s, stroke-width 0.16s;
  }
  .edge-call { stroke: var(--blue); stroke-width: 2; opacity: 0.72; }
  .edge-ret { stroke: var(--emerald); stroke-width: 2; stroke-dasharray: 5 4; opacity: 0.72; }
  .edge-cache { stroke: var(--violet); }
  .edge-dim { opacity: 0.14 !important; }
  .edge-hot { opacity: 1 !important; stroke-width: 3.2 !important; filter: drop-shadow(0 0 6px rgba(88, 166, 255, 0.55)); }
  .edge-ret.edge-hot { filter: drop-shadow(0 0 6px rgba(63, 185, 80, 0.65)); stroke-dasharray: 7 4; animation: flowDash 0.7s linear infinite; }
  .edge-call.edge-hot { stroke-dasharray: 8 4; animation: flowDash 0.7s linear infinite; }
  @keyframes flowDash {
    to { stroke-dashoffset: -22; }
  }

  .edge-label-group { pointer-events: auto; cursor: pointer; transition: opacity 0.16s; }
  .edge-label-bg { rx: 5; ry: 5; stroke-width: 1; }
  .edge-label-text {
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 600;
    dominant-baseline: central;
    text-anchor: middle;
  }

  .cards-layer {
    position: absolute;
    top: 0; left: 0;
    z-index: 10;
  }

  /* Frame Code-Copy Cards */
  .frame-card {
    position: absolute;
    min-width: 320px;
    max-width: 560px;
    background: var(--surface);
    border: 1.5px solid var(--border);
    border-radius: 10px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    transition: border-color 0.16s, box-shadow 0.16s, opacity 0.18s;
    user-select: text;
  }
  .frame-card:hover { border-color: var(--border-strong); }
  .frame-card.selected {
    border-color: var(--blue);
    box-shadow: 0 0 0 2px rgba(88, 166, 255, 0.28), 0 14px 36px rgba(0, 0, 0, 0.6);
    z-index: 18;
  }
  .frame-card.active-step {
    border-color: var(--cyan);
    box-shadow: 0 0 0 2.5px rgba(57, 208, 216, 0.35), 0 16px 40px rgba(0, 0, 0, 0.65);
    z-index: 20;
  }
  .frame-card.is-base-case { border-color: rgba(63, 185, 80, 0.65); }
  .frame-card.is-cache-hit {
    border-color: rgba(188, 140, 255, 0.65);
    background: linear-gradient(180deg, rgba(188, 140, 255, 0.08), var(--surface));
    min-width: 260px;
    max-width: 360px;
  }
  .frame-card.is-error { border-color: var(--rose); }
  .frame-card.dimmed { opacity: 0.26; }
  .frame-card.search-match {
    box-shadow: 0 0 0 2.5px rgba(227, 179, 65, 0.7), 0 12px 32px rgba(0,0,0,0.6);
  }

  .card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 7px 10px;
    background: var(--surface-2);
    border-bottom: 1px solid var(--border);
    border-radius: 9px 9px 0 0;
    cursor: pointer;
  }
  .card-title-wrap {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    flex: 1;
  }
  .frame-id-badge {
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    color: var(--text-dim);
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 5px;
    padding: 1px 6px;
    flex-shrink: 0;
  }
  .frame-fn-name {
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    color: var(--code-fn);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .card-badges {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }
  .status-pill {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    padding: 2px 6px;
    border-radius: 5px;
    letter-spacing: 0.2px;
  }
  .pill-base { background: rgba(63, 185, 80, 0.18); color: var(--emerald); border: 1px solid rgba(63, 185, 80, 0.45); }
  .pill-cache { background: rgba(188, 140, 255, 0.18); color: var(--violet); border: 1px solid rgba(188, 140, 255, 0.45); }
  .pill-ret { background: rgba(63, 185, 80, 0.12); color: #7ee787; border: 1px solid rgba(63, 185, 80, 0.3); max-width: 150px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .pill-run { background: rgba(57, 208, 216, 0.16); color: var(--cyan); border: 1px solid rgba(57, 208, 216, 0.45); }
  .pill-wait { background: rgba(227, 179, 65, 0.16); color: var(--amber); border: 1px solid rgba(227, 179, 65, 0.4); }
  .pill-leaf { background: rgba(146, 164, 192, 0.12); color: var(--text-dim); border: 1px solid var(--border); }
  .pill-err { background: rgba(248, 81, 73, 0.18); color: var(--rose); border: 1px solid rgba(248, 81, 73, 0.45); }

  .collapse-btn {
    background: var(--bg);
    border: 1px solid var(--border);
    color: var(--text-dim);
    border-radius: 5px;
    font-family: var(--font-mono);
    font-size: 10px;
    padding: 1px 6px;
    cursor: pointer;
  }
  .collapse-btn:hover { color: var(--text); border-color: var(--blue); }

  /* Inputs Strip */
  .inputs-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 5px;
    padding: 5px 10px;
    background: rgba(88, 166, 255, 0.06);
    border-bottom: 1px solid var(--border);
    font-family: var(--font-mono);
    font-size: 11px;
  }
  .inputs-label {
    color: var(--blue);
    font-weight: 700;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    margin-right: 2px;
  }
  .arg-chip {
    background: var(--bg);
    border: 1px solid rgba(88, 166, 255, 0.3);
    border-radius: 4px;
    padding: 1px 6px;
    color: var(--text);
  }
  .arg-chip .k { color: var(--text-dim); }
  .arg-chip .v { color: var(--amber); font-weight: 600; }

  /* Loop / Pass Switcher inside card */
  .pass-strip {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-wrap: wrap;
    padding: 4px 10px;
    background: rgba(227, 179, 65, 0.05);
    border-bottom: 1px solid var(--border);
    font-size: 10.5px;
    color: var(--text-dim);
  }
  .pass-btn {
    font-family: var(--font-mono);
    font-size: 10px;
    padding: 1px 6px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: var(--bg);
    color: var(--text-dim);
    cursor: pointer;
  }
  .pass-btn.active {
    background: rgba(227, 179, 65, 0.2);
    border-color: var(--amber);
    color: var(--amber);
    font-weight: 700;
  }

  /* Code Copy Table */
  .code-body {
    padding: 5px 0;
    font-family: var(--font-mono);
    font-size: 11.5px;
    line-height: 1.48;
  }
  .code-row {
    display: flex;
    align-items: flex-start;
    padding: 1px 10px 1px 0;
    border-left: 3px solid transparent;
    position: relative;
    transition: background 0.12s;
  }
  .code-row.line-active {
    background: rgba(57, 208, 216, 0.14);
    border-left-color: var(--cyan);
  }
  .code-row.line-waiting {
    background: rgba(88, 166, 255, 0.12);
    border-left-color: var(--blue);
  }
  .code-row.line-base {
    background: rgba(63, 185, 80, 0.13);
    border-left-color: var(--emerald);
  }
  .code-row.line-returned {
    background: rgba(63, 185, 80, 0.14);
    border-left-color: var(--emerald);
  }
  .code-row.line-unvisited { opacity: 0.45; }

  .ln-col {
    width: 34px;
    padding-right: 7px;
    text-align: right;
    color: var(--text-muted);
    font-size: 10.5px;
    flex-shrink: 0;
    user-select: none;
  }
  .code-content-col {
    flex: 1;
    min-width: 0;
  }
  .code-text {
    white-space: pre;
    overflow-x: auto;
  }
  .line-annots {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin: 2px 0 3px 0;
  }

  .annot-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    padding: 1px 6px;
    border-radius: 4px;
    max-width: 100%;
    word-break: break-word;
  }
  .annot-cond-true {
    background: rgba(63, 185, 80, 0.16);
    border: 1px solid rgba(63, 185, 80, 0.45);
    color: #7ee787;
  }
  .annot-cond-false {
    background: rgba(227, 179, 65, 0.13);
    border: 1px solid rgba(227, 179, 65, 0.35);
    color: var(--amber);
  }
  .annot-diff {
    background: rgba(57, 208, 216, 0.12);
    border: 1px solid rgba(57, 208, 216, 0.35);
    color: #9be9ef;
  }
  .annot-ret {
    background: rgba(63, 185, 80, 0.2);
    border: 1px solid rgba(63, 185, 80, 0.55);
    color: #aff5b4;
    font-weight: 700;
  }
  .annot-visits {
    background: var(--surface-3);
    border: 1px solid var(--border);
    color: var(--text-dim);
    font-size: 10px;
  }

  .call-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    padding: 1px 6px;
    border-radius: 4px;
    background: rgba(88, 166, 255, 0.14);
    border: 1px solid rgba(88, 166, 255, 0.42);
    color: #a5d6ff;
    cursor: pointer;
    transition: transform 0.1s, background 0.12s;
  }
  .call-chip:hover, .call-chip.hot {
    background: rgba(88, 166, 255, 0.28);
    border-color: var(--blue);
    transform: translateY(-0.5px);
  }
  .call-chip.cache {
    background: rgba(188, 140, 255, 0.16);
    border-color: rgba(188, 140, 255, 0.45);
    color: #d2a8ff;
  }
  .call-chip .ret-arrow { color: var(--emerald); font-weight: 700; }

  /* Card State Footer */
  .state-footer {
    border-top: 1px solid var(--border);
    background: rgba(11, 15, 23, 0.55);
    padding: 6px 10px;
    border-radius: 0 0 9px 9px;
    font-family: var(--font-mono);
    font-size: 10.5px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .state-kv-list {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .state-kv {
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 1px 6px;
    color: var(--text);
  }
  .state-kv.changed {
    border-color: rgba(57, 208, 216, 0.6);
    background: rgba(57, 208, 216, 0.12);
  }
  .state-kv .sk { color: var(--text-dim); }
  .state-kv .sv { color: #d2a8ff; }

  .mini-grid-wrap {
    display: flex;
    align-items: flex-start;
    gap: 6px;
  }
  .mini-grid-name { color: var(--text-dim); padding-top: 2px; }
  .mini-grid {
    display: inline-grid;
    gap: 1px;
    background: var(--border);
    border: 1px solid var(--border);
    border-radius: 4px;
    overflow: hidden;
  }
  .mini-cell {
    min-width: 17px;
    height: 17px;
    padding: 0 3px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--bg);
    color: var(--text-dim);
    font-size: 10px;
  }
  .mini-cell.queen { background: rgba(227, 179, 65, 0.22); color: var(--amber); font-weight: 700; }
  .mini-cell.changed { background: rgba(57, 208, 216, 0.26); color: #fff; font-weight: 700; }

  /* Cache Hit Compact Card Body */
  .cache-body {
    padding: 8px 10px;
    font-family: var(--font-mono);
    font-size: 11px;
    color: #d2a8ff;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  /* Syntax Tokens */
  .tok-kw { color: var(--code-kw); font-weight: 600; }
  .tok-str { color: var(--code-str); }
  .tok-num { color: var(--code-num); }
  .tok-cmt { color: var(--code-cmt); font-style: italic; }
  .tok-self { color: var(--code-self); }
  .tok-fn { color: var(--code-fn); }

  /* Right Inspector Drawer */
  .inspector {
    width: 340px;
    flex-shrink: 0;
    height: 100%;
    background: rgba(16, 22, 34, 0.98);
    border-left: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    z-index: 38;
  }
  body.inspector-collapsed .inspector { display: none; }
  .insp-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 9px 12px;
    border-bottom: 1px solid var(--border);
    font-size: 12px;
    font-weight: 700;
  }
  .insp-body {
    flex: 1;
    overflow-y: auto;
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    user-select: text;
  }
  .insp-sec-title {
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: var(--text-muted);
    font-weight: 700;
    margin-bottom: 5px;
  }
  .stack-item {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    padding: 5px 8px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    font-family: var(--font-mono);
    font-size: 11px;
    cursor: pointer;
    margin-bottom: 4px;
  }
  .stack-item:hover { border-color: var(--blue); }
  .stack-item.active { border-color: var(--cyan); background: rgba(57, 208, 216, 0.1); }

  .var-table {
    width: 100%;
    border-collapse: collapse;
    font-family: var(--font-mono);
    font-size: 11px;
  }
  .var-table td {
    padding: 4px 6px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
    word-break: break-word;
  }
  .var-table td:first-child { color: var(--text-dim); width: 34%; }
  .var-table tr.changed td { background: rgba(57, 208, 216, 0.09); }

  .stdout-box {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 7px;
    font-family: var(--font-mono);
    font-size: 11px;
    white-space: pre-wrap;
    color: var(--text-dim);
    max-height: 150px;
    overflow: auto;
  }

  /* Minimap */
  .minimap {
    position: absolute;
    left: 14px;
    bottom: 14px;
    width: 185px;
    height: 120px;
    background: rgba(13, 18, 29, 0.9);
    border: 1px solid var(--border);
    border-radius: 8px;
    z-index: 30;
    overflow: hidden;
    cursor: crosshair;
    box-shadow: 0 8px 24px rgba(0,0,0,0.5);
  }
  .minimap canvas { width: 100%; height: 100%; display: block; }

  .zoom-pill {
    position: absolute;
    left: 210px;
    bottom: 14px;
    background: rgba(13, 18, 29, 0.9);
    border: 1px solid var(--border);
    border-radius: 7px;
    padding: 4px 8px;
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--text-dim);
    z-index: 30;
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .zoom-pill button {
    background: none; border: none; color: var(--text); cursor: pointer; font-size: 13px; padding: 0 3px;
  }
</style>
</head>
<body>
  <div class="topbar">
    <div class="brand" title="__PAGE_TITLE__">
      <span class="brand-dot"></span>
      <span id="brandTitle">__PAGE_TITLE__</span>
    </div>

    <div class="pill-group">
      <button class="btn tab active" id="btnModeFull" title="Show complete recursion tree with all code copies (M)">Full Tree</button>
      <button class="btn tab" id="btnModeStep" title="Step-by-step live execution playback (M)">Step-by-Step</button>
    </div>

    <div class="step-controls" id="stepControls">
      <button class="btn" id="btnStart" title="First step">⏮</button>
      <button class="btn" id="btnPrev" title="Previous step (Left Arrow)">◀</button>
      <button class="btn primary" id="btnPlay" title="Play / Pause (Space)">▶ Play</button>
      <button class="btn" id="btnNext" title="Next step (Right Arrow)">▶</button>
      <button class="btn" id="btnEnd" title="Last step">⏭</button>
      <input type="range" class="step-slider" id="stepSlider" min="0" max="0" value="0" />
      <span class="step-counter" id="stepCounter">0 / 0</span>
      <button class="btn" id="btnNextBase" title="Jump to next base case or cache hit">Next Base</button>
      <button class="btn" id="btnNextRet" title="Jump to next return arrow">Next Return</button>
    </div>

    <div class="sep"></div>

    <button class="btn" id="btnFit" title="Fit entire tree in view (F)">Fit</button>
    <button class="btn" id="btnCompact" title="Collapse unexecuted lines & variable footers">Compact</button>
    <button class="btn active-toggle" id="btnToggleCached" title="Show or hide @cache / @lru_cache hit nodes (H)">⚡ Cached</button>
    <input type="text" class="search-box" id="searchBox" placeholder="Find #id, arg, return..." />
    <button class="btn" id="btnToggleInsp" style="margin-left:auto;" title="Toggle Inspector Panel">Inspector</button>
  </div>

  <div class="subbar">
    <div class="subbar-left">
      <div class="narrative" id="narrative">Full Recursion Tree View — click any code frame or call chip to inspect arrows and variable state.</div>
      <div id="warnSlot"></div>
    </div>
    <div class="stats-row" id="statsRow"></div>
    <div class="legend">
      <span class="legend-item"><span class="leg-line leg-call"></span>Call + Inputs</span>
      <span class="legend-item"><span class="leg-line leg-ret"></span>Return Value</span>
      <span class="legend-item"><span class="leg-line leg-cache"></span>@cache Hit</span>
    </div>
  </div>

  <div class="workspace">
    <div class="viewport" id="viewport">
      <div class="world" id="world">
        <svg class="edge-svg" id="edgeSvg"></svg>
        <div class="cards-layer" id="cardsLayer"></div>
      </div>
      <div class="minimap" id="minimap"><canvas id="minimapCanvas"></canvas></div>
      <div class="zoom-pill">
        <button id="btnZoomOut" title="Zoom out">-</button>
        <span id="zoomLabel">100%</span>
        <button id="btnZoomIn" title="Zoom in">+</button>
        <button id="btnZoomReset" title="Reset 100%">1:1</button>
      </div>
    </div>

    <aside class="inspector" id="inspector">
      <div class="insp-header">
        <span id="inspTitle">Inspector</span>
        <button class="btn" id="btnCenterSelected" style="padding:2px 7px;font-size:11px;">Center Frame</button>
      </div>
      <div class="insp-body" id="inspBody"></div>
    </aside>
  </div>

<script id="trace-data" type="application/json">__TRACE_JSON__</script>
<script>
(() => {
  const TRACE = JSON.parse(document.getElementById("trace-data").textContent);

  // State
  let mode = "full"; // "full" | "step"
  let currentStep = Math.max(0, TRACE.events.length - 1);
  let playing = false;
  let playTimer = null;
  let compactMode = false;
  let showCached = true;
  let selectedFrameId = TRACE.roots.length ? TRACE.roots[0] : null;
  let hoveredEdgeChildId = null;
  let searchQuery = "";
  const collapsedFrames = new Set(); // frames whose child subtrees are hidden
  const cardPassSelection = new Map(); // frame_id -> null (all/latest) | passIndex

  // Pan & zoom
  let panX = 40, panY = 40, scale = 1;
  let worldBounds = { w: 1200, h: 900 };
  let nodePositions = new Map(); // frame_id -> {x, y, w, h, lineOffsets: Map<lineno, y>}

  // DOM refs
  const viewport = document.getElementById("viewport");
  const world = document.getElementById("world");
  const edgeSvg = document.getElementById("edgeSvg");
  const cardsLayer = document.getElementById("cardsLayer");
  const statsRow = document.getElementById("statsRow");
  const warnSlot = document.getElementById("warnSlot");
  const narrative = document.getElementById("narrative");
  const stepSlider = document.getElementById("stepSlider");
  const stepCounter = document.getElementById("stepCounter");
  const inspBody = document.getElementById("inspBody");
  const inspTitle = document.getElementById("inspTitle");
  const minimap = document.getElementById("minimap");
  const minimapCanvas = document.getElementById("minimapCanvas");
  const zoomLabel = document.getElementById("zoomLabel");

  // Utils
  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatSnap(snap, maxLen = 64) {
    const out = formatSnapInner(snap);
    return out.length > maxLen ? out.slice(0, maxLen - 3) + "..." : out;
  }

  function formatSnapInner(s) {
    if (s === null || s === undefined) return "None";
    if (typeof s === "boolean") return s ? "True" : "False";
    if (typeof s === "number") return String(s);
    if (typeof s === "string") return JSON.stringify(s);
    if (typeof s !== "object") return String(s);
    const t = s._t;
    if (t === "float" || t === "opaque" || t === "cycle") return String(s.v ?? s.r);
    if (t === "treenode") {
      const p = [];
      if (s.left !== null && s.left !== undefined) p.push("L=" + formatSnapInner(s.left));
      if (s.right !== null && s.right !== undefined) p.push("R=" + formatSnapInner(s.right));
      return `Tree(${formatSnapInner(s.val)})${p.length ? " (" + p.join(", ") + ")" : ""}`;
    }
    if (t === "listnode") return `List(${s.vals.map(formatSnapInner).join("->")}${s.truncated ? "->..." : ""})`;
    if (t === "graphnode") return `Node(${formatSnapInner(s.val)} -> [${s.neighbors.map(formatSnapInner).join(",")}])`;
    if (t === "grid") {
      if (s.rows.length <= 4 && s.rows[0].length <= 6) {
        return "[" + s.rows.map(r => "[" + r.map(formatSnapInner).join(",") + "]").join(", ") + "]";
      }
      return `Grid(${s.rows.length}x${s.rows[0].length})`;
    }
    if (t === "list") return `[${s.items.map(formatSnapInner).join(", ")}${s.more ? ", ...+" + s.more : ""}]`;
    if (t === "tuple") return `(${s.items.map(formatSnapInner).join(", ")}${s.items.length === 1 && !s.more ? "," : ""}${s.more ? ", ...+" + s.more : ""})`;
    if (t === "deque") return `deque([${s.items.map(formatSnapInner).join(", ")}])`;
    if (t === "set" || t === "frozenset") {
      if (!s.items.length && !s.more) return t + "()";
      return `{${s.items.map(formatSnapInner).join(", ")}${s.more ? ", ...+" + s.more : ""}}`;
    }
    if (t === "dict") {
      const pairs = s.entries.map(([k, _ks, v]) => `${k}: ${formatSnapInner(v)}`);
      if (s.more) pairs.push(`...+${s.more}`);
      return `{${pairs.join(", ")}}`;
    }
    if (t === "obj") {
      const attrs = Object.entries(s.attrs || {}).map(([k, v]) => `${k}=${formatSnapInner(v)}`);
      return `${s.cls}(${attrs.join(", ")})`;
    }
    return JSON.stringify(s);
  }

  // Lightweight Python syntax highlighter
  const PY_KW = new Set([
    "def", "class", "if", "elif", "else", "for", "while", "in", "not", "and", "or",
    "return", "break", "continue", "pass", "import", "from", "as", "nonlocal", "global",
    "True", "False", "None", "is", "lambda", "with", "try", "except", "finally", "raise", "yield"
  ]);
  function highlightPython(line) {
    let i = 0, out = "";
    const n = line.length;
    while (i < n) {
      const ch = line[i];
      if (ch === "#") {
        out += `<span class="tok-cmt">${esc(line.slice(i))}</span>`;
        break;
      }
      if (ch === '"' || ch === "'") {
        const q = ch;
        let j = i + 1;
        while (j < n) {
          if (line[j] === "\\") { j += 2; continue; }
          if (line[j] === q) { j++; break; }
          j++;
        }
        out += `<span class="tok-str">${esc(line.slice(i, j))}</span>`;
        i = j;
        continue;
      }
      if (/[0-9]/.test(ch) && (i === 0 || !/[A-Za-z0-9_]/.test(line[i - 1]))) {
        let j = i + 1;
        while (j < n && (/[0-9._eE]/.test(line[j]) || ((line[j] === "+" || line[j] === "-") && /[eE]/.test(line[j - 1])))) j++;
        out += `<span class="tok-num">${esc(line.slice(i, j))}</span>`;
        i = j;
        continue;
      }
      if (/[A-Za-z_]/.test(ch)) {
        let j = i + 1;
        while (j < n && /[A-Za-z0-9_]/.test(line[j])) j++;
        const word = line.slice(i, j);
        if (PY_KW.has(word)) {
          out += `<span class="tok-kw">${esc(word)}</span>`;
        } else if (word === "self") {
          out += `<span class="tok-self">self</span>`;
        } else if (line[j] === "(") {
          out += `<span class="tok-fn">${esc(word)}</span>`;
        } else {
          out += esc(word);
        }
        i = j;
        continue;
      }
      out += esc(ch);
      i++;
    }
    return out;
  }

  // Build per-frame runtime view up to step `maxStep`
  function computeViewState(maxStep) {
    const visibleFrames = new Map(); // id -> frameViewState
    const fnMap = TRACE.functions;
    let activeFrameId = null;
    let activeCallEdge = null; // { parentId, childId, lineno, label }
    let activeRetEdge = null;  // { parentId, childId, lineno, label }

    const limit = mode === "full" ? TRACE.events.length - 1 : maxStep;
    for (let idx = 0; idx <= limit && idx < TRACE.events.length; idx++) {
      const ev = TRACE.events[idx];
      if (ev.kind === "enter" || ev.kind === "cache_hit") {
        const meta = TRACE.frames[ev.frame_id];
        const fnMeta = fnMap[meta.func_id];
        const st = {
          meta,
          fnMeta,
          state: ev.state || meta.init_state || {},
          prevDiffVars: new Set(),
          activeLine: null,
          waitingLine: null,
          returnedLine: null,
          status: ev.kind === "cache_hit" ? "cache_hit" : "running",
          lineRecords: new Map(), // lineno -> Array<PassRecord>
          passes: [{}], // passIdx -> { lines: Map<lineno, rec> }
          currentPass: 0,
          seenLoopHeaderOnce: new Set(),
          allCallsOnLine: new Map(), // lineno -> Array<callInfo>
        };
        visibleFrames.set(ev.frame_id, st);
        activeFrameId = ev.frame_id;
      } else if (ev.kind === "call_spawn") {
        const pst = visibleFrames.get(ev.frame_id);
        if (pst) {
          pst.waitingLine = ev.lineno;
          pst.activeLine = ev.lineno;
          pst.status = "waiting";
          activeFrameId = ev.frame_id;
          activeCallEdge = {
            parentId: ev.frame_id,
            childId: ev.child_id,
            lineno: ev.lineno,
            label: ev.args_short || ev.call_expr,
            isCacheHit: !!ev.is_cache_hit,
          };
          activeRetEdge = null;
        }
      } else if (ev.kind === "child_return") {
        const pst = visibleFrames.get(ev.frame_id);
        if (pst) {
          pst.activeLine = ev.lineno;
          pst.waitingLine = null;
          pst.status = "running";
          const arr = pst.allCallsOnLine.get(ev.lineno) || [];
          arr.push({
            child_id: ev.child_id,
            call_expr: ev.call_expr,
            return_repr: ev.return_val ? ev.return_val.repr : "None",
            is_cache_hit: !!ev.is_cache_hit,
            passIdx: pst.currentPass,
          });
          pst.allCallsOnLine.set(ev.lineno, arr);
          activeFrameId = ev.frame_id;
          activeRetEdge = {
            parentId: ev.frame_id,
            childId: ev.child_id,
            lineno: ev.lineno,
            label: "↩ " + (ev.return_val ? ev.return_val.repr : "None"),
            isCacheHit: !!ev.is_cache_hit,
          };
          activeCallEdge = null;
        }
      } else if (ev.kind === "line_exec") {
        const st = visibleFrames.get(ev.frame_id);
        if (st) {
          const isForLine = st.fnMeta && st.fnMeta.for_lines.includes(ev.lineno);
          const isWhileLine = st.fnMeta && st.fnMeta.cond_lines.includes(ev.lineno) &&
            st.fnMeta.lines.some(l => l.lineno === ev.lineno && /^\s*while\b/.test(l.code));
          if (isForLine || isWhileLine) {
            if (st.seenLoopHeaderOnce.has(ev.lineno)) {
              const hasNewIter = isForLine
                ? (ev.diffs && ev.diffs.length > 0)
                : (ev.cond && ev.cond.outcome === true);
              if (hasNewIter) {
                st.currentPass += 1;
                st.passes.push({});
              }
            } else {
              if (st.seenLoopHeaderOnce.size > 0) {
                st.currentPass += 1;
                st.passes.push({});
              }
              st.seenLoopHeaderOnce.add(ev.lineno);
            }
          }

          st.state = ev.state || st.state;
          st.prevDiffVars = new Set((ev.diffs || []).map(d => d.var));
          st.activeLine = ev.lineno;
          st.waitingLine = null;
          st.status = "running";

          const rec = {
            step: ev.step,
            passIdx: st.currentPass,
            state: st.state,
            diffs: ev.diffs || [],
            cond: ev.cond || null,
            child_calls: ev.child_calls || [],
          };
          const list = st.lineRecords.get(ev.lineno) || [];
          list.push(rec);
          st.lineRecords.set(ev.lineno, list);
          activeFrameId = ev.frame_id;
          activeCallEdge = null;
          activeRetEdge = null;
        }
      } else if (ev.kind === "return") {
        const st = visibleFrames.get(ev.frame_id);
        if (st) {
          st.state = ev.state || st.state;
          st.returnedLine = ev.lineno;
          st.activeLine = ev.lineno;
          st.waitingLine = null;
          st.status = ev.is_base_case ? "base_case" : "returned";
          activeFrameId = ev.frame_id;
          activeCallEdge = null;
        }
      } else if (ev.kind === "error") {
        const st = visibleFrames.get(ev.frame_id);
        if (st) {
          st.status = "error";
          st.activeLine = ev.lineno;
          activeFrameId = ev.frame_id;
        }
      }
    }

    if (mode === "full") {
      // Clear transient step highlights in full view
      for (const st of visibleFrames.values()) {
        st.activeLine = null;
        st.waitingLine = null;
        if (st.meta.status === "truncated") st.status = "truncated";
        else if (st.meta.status === "error") st.status = "error";
        else if (st.meta.is_cache_hit) st.status = "cache_hit";
        else if (st.meta.hit_base_case) st.status = "base_case";
        else if (st.meta.is_leaf) st.status = "leaf";
        else st.status = "returned";
      }
      activeFrameId = null;
      activeCallEdge = null;
      activeRetEdge = null;
    }

    return { visibleFrames, activeFrameId, activeCallEdge, activeRetEdge, limit };
  }

  function countHiddenDescendants(frameId) {
    const f = TRACE.frames[frameId];
    if (!f) return 0;
    let total = 0;
    for (const cid of f.children) {
      total += 1 + countHiddenDescendants(cid);
    }
    return total;
  }

  function isSubtreeVisible(frameId, visibleFrames) {
    if (!visibleFrames.has(frameId)) return false;
    const f = TRACE.frames[frameId];
    if (!showCached && f && f.is_cache_hit) return false;
    let p = f.parent_id;
    while (p !== null && p !== undefined) {
      if (collapsedFrames.has(p)) return false;
      p = TRACE.frames[p].parent_id;
    }
    return true;
  }

  function renderFrameCard(st, viewState) {
    const f = st.meta;
    const fn = st.fnMeta;
    const el = document.createElement("div");
    const classes = ["frame-card"];
    if (f.frame_id === selectedFrameId) classes.push("selected");
    if (mode === "step" && f.frame_id === viewState.activeFrameId) classes.push("active-step");
    if (st.status === "base_case") classes.push("is-base-case");
    if (st.status === "cache_hit") classes.push("is-cache-hit");
    if (st.status === "error") classes.push("is-error");
    if (searchQuery) {
      const hay = `#${f.frame_id} ${f.call_label} ${f.return_val ? f.return_val.repr : ""} ${st.status}`.toLowerCase();
      if (hay.includes(searchQuery)) classes.push("search-match");
    }
    el.className = classes.join(" ");
    el.dataset.frameId = f.frame_id;

    // Status pill
    let pillHtml = "";
    if (st.status === "cache_hit") pillHtml = `<span class="status-pill pill-cache">⚡ CACHE HIT</span>`;
    else if (st.status === "base_case") pillHtml = `<span class="status-pill pill-base">BASE CASE</span>`;
    else if (st.status === "leaf") pillHtml = `<span class="status-pill pill-leaf">LEAF</span>`;
    else if (st.status === "error") pillHtml = `<span class="status-pill pill-err">ERROR</span>`;
    else if (st.status === "waiting") pillHtml = `<span class="status-pill pill-wait">WAITING</span>`;
    else if (st.status === "running") pillHtml = `<span class="status-pill pill-run">RUNNING</span>`;
    else if (f.return_val) pillHtml = `<span class="status-pill pill-ret" title="${esc(f.return_val.repr)}">↩ ${esc(f.return_val.repr)}</span>`;

    const hasChildren = f.children && f.children.length > 0;
    const isCollapsed = collapsedFrames.has(f.frame_id);
    const hiddenCount = isCollapsed ? countHiddenDescendants(f.frame_id) : 0;
    const collapseBtn = hasChildren
      ? `<button class="collapse-btn" data-collapse="${f.frame_id}" title="Collapse/expand subtree">${isCollapsed ? `+${hiddenCount}` : "−"}</button>`
      : "";

    // Header
    const header = document.createElement("div");
    header.className = "card-header";
    header.innerHTML = `
      <div class="card-title-wrap">
        <span class="frame-id-badge">#${f.frame_id}</span>
        <span class="frame-fn-name" title="${esc(f.qualname)}">${esc(f.func_name)}()</span>
      </div>
      <div class="card-badges">
        ${pillHtml}
        ${collapseBtn}
      </div>
    `;
    header.addEventListener("click", (e) => {
      if (e.target && e.target.dataset && e.target.dataset.collapse !== undefined) {
        e.stopPropagation();
        const cid = Number(e.target.dataset.collapse);
        if (collapsedFrames.has(cid)) collapsedFrames.delete(cid);
        else collapsedFrames.add(cid);
        renderAll();
        return;
      }
      selectFrame(f.frame_id);
    });
    el.appendChild(header);

    // Inputs strip
    const inputsStrip = document.createElement("div");
    inputsStrip.className = "inputs-strip";
    if (f.args && f.args.length) {
      inputsStrip.innerHTML = `<span class="inputs-label">In</span>` +
        f.args.map(a => `<span class="arg-chip"><span class="k">${esc(a.name)}</span>=<span class="v">${esc(a.repr)}</span></span>`).join("");
    } else {
      inputsStrip.innerHTML = `<span class="inputs-label">In</span><span class="arg-chip"><span class="k">(no args)</span></span>`;
    }
    el.appendChild(inputsStrip);

    // Cache hit compact body
    if (f.is_cache_hit) {
      const cb = document.createElement("div");
      cb.className = "cache-body";
      cb.innerHTML = `
        <div>Returned immediately from <strong>@cache / @lru_cache</strong></div>
        <div>Return value: <span class="annot-badge annot-ret">↩ ${esc(f.return_val ? f.return_val.repr : "None")}</span></div>
      `;
      el.appendChild(cb);
      el.addEventListener("click", () => selectFrame(f.frame_id));
      return el;
    }

    // Pass switcher when loop has multiple passes
    const totalPasses = st.passes.length;
    const selectedPass = cardPassSelection.get(f.frame_id) ?? null;
    if (totalPasses > 1 && mode === "full") {
      const ps = document.createElement("div");
      ps.className = "pass-strip";
      let html = `<span>Pass:</span><button class="pass-btn ${selectedPass === null ? "active" : ""}" data-pass="all">All (${totalPasses})</button>`;
      html += `<button class="pass-btn" data-pass="prev" title="Previous iteration">◀</button>`;
      if (totalPasses <= 8) {
        for (let p = 0; p < totalPasses; p++) {
          html += `<button class="pass-btn ${selectedPass === p ? "active" : ""}" data-pass="${p}">#${p + 1}</button>`;
        }
      } else {
        const cur = selectedPass ?? 0;
        const start = Math.max(0, Math.min(totalPasses - 6, cur - 2));
        const end = Math.min(totalPasses, start + 6);
        if (start > 0) html += `<button class="pass-btn" data-pass="0">#1</button><span>..</span>`;
        for (let p = start; p < end; p++) {
          html += `<button class="pass-btn ${selectedPass === p ? "active" : ""}" data-pass="${p}">#${p + 1}</button>`;
        }
        if (end < totalPasses) html += `<span>..</span><button class="pass-btn" data-pass="${totalPasses - 1}">#${totalPasses}</button>`;
      }
      html += `<button class="pass-btn" data-pass="next" title="Next iteration">▶</button>`;
      ps.innerHTML = html;
      ps.addEventListener("click", (e) => {
        const btn = e.target.closest(".pass-btn");
        if (!btn) return;
        e.stopPropagation();
        const val = btn.dataset.pass;
        if (val === "all") cardPassSelection.set(f.frame_id, null);
        else if (val === "prev") {
          const nextIdx = selectedPass === null ? totalPasses - 1 : Math.max(0, selectedPass - 1);
          cardPassSelection.set(f.frame_id, nextIdx);
        } else if (val === "next") {
          const nextIdx = selectedPass === null ? 0 : Math.min(totalPasses - 1, selectedPass + 1);
          cardPassSelection.set(f.frame_id, nextIdx);
        } else {
          cardPassSelection.set(f.frame_id, Number(val));
        }
        renderAll();
      });
      el.appendChild(ps);
    }

    // Exact code copy lines
    const codeBody = document.createElement("div");
    codeBody.className = "code-body";
    const lineEls = new Map();

    for (const lineObj of fn.lines) {
      const ln = lineObj.lineno;
      const visits = st.lineRecords.get(ln) || [];
      const callsOnLine = st.allCallsOnLine.get(ln) || [];

      // Filter visits / calls if specific pass selected
      let chosenRec = null;
      if (selectedPass !== null && mode === "full") {
        chosenRec = visits.find(v => v.passIdx === selectedPass) || null;
      } else if (visits.length) {
        chosenRec = [...visits].reverse().find(
          v => (v.diffs && v.diffs.length) || v.cond || (v.child_calls && v.child_calls.length)
        ) || visits[visits.length - 1];
      }

      const visibleCalls = (selectedPass !== null && mode === "full")
        ? callsOnLine.filter(c => c.passIdx === selectedPass)
        : callsOnLine;

      const wasVisited = visits.length > 0 || callsOnLine.length > 0 || st.activeLine === ln || st.returnedLine === ln;
      if (compactMode && !wasVisited && lineObj.code.trim() !== "" && !lineObj.code.trim().startsWith("def ")) {
        continue;
      }

      const row = document.createElement("div");
      const rCls = ["code-row"];
      if (st.waitingLine === ln) rCls.push("line-waiting");
      else if (st.activeLine === ln) rCls.push("line-active");
      if (st.returnedLine === ln) rCls.push("line-returned");
      if (chosenRec && chosenRec.cond && chosenRec.cond.is_base_case) rCls.push("line-base");
      if (!wasVisited && mode === "full" && !lineObj.code.trim().startsWith("def ") && !lineObj.code.trim().startsWith("@")) {
        rCls.push("line-unvisited");
      }
      row.className = rCls.join(" ");
      row.dataset.lineno = ln;

      // Annotations
      const annots = [];
      if (chosenRec && chosenRec.cond) {
        const c = chosenRec.cond;
        const baseTag = c.is_base_case ? " • BASE CASE" : "";
        annots.push(`<span class="annot-badge ${c.outcome ? "annot-cond-true" : "annot-cond-false"}">${esc(c.text)}${baseTag}</span>`);
      }
      if (chosenRec && chosenRec.diffs && chosenRec.diffs.length) {
        for (const d of chosenRec.diffs) {
          annots.push(`<span class="annot-badge annot-diff">${esc(d.text)}</span>`);
        }
      }
      if (visits.length > 1 && selectedPass === null) {
        annots.push(`<span class="annot-badge annot-visits" title="Executed ${visits.length} times — use Pass # buttons above to inspect each iteration">×${visits.length}</span>`);
      }
      let hiddenCachedOnLine = 0;
      for (let ci = 0; ci < visibleCalls.length; ci++) {
        const cc = visibleCalls[ci];
        if (!showCached && cc.is_cache_hit) {
          hiddenCachedOnLine += 1;
          continue;
        }
        const badgeNum = ci + 1;
        const hotCls = hoveredEdgeChildId === cc.child_id ? "hot" : "";
        const cacheCls = cc.is_cache_hit ? "cache" : "";
        const icon = cc.is_cache_hit ? "⚡" : `#${badgeNum}`;
        annots.push(
          `<span class="call-chip ${cacheCls} ${hotCls}" data-child-id="${cc.child_id}" title="Click to jump to Frame #${cc.child_id}">` +
          `<span>${icon} ${esc(cc.call_expr)}</span> <span class="ret-arrow">↩ ${esc(cc.return_repr)}</span>` +
          `</span>`
        );
      }
      if (hiddenCachedOnLine > 0) {
        annots.push(`<span class="annot-badge annot-visits" title="Click '⚡ Cached' in toolbar to show cached calls">${hiddenCachedOnLine} cached hidden</span>`);
      }
      if (mode === "step" && st.waitingLine === ln && viewState.activeCallEdge && viewState.activeCallEdge.parentId === f.frame_id) {
        annots.push(`<span class="annot-badge annot-diff">calling #${viewState.activeCallEdge.childId}...</span>`);
      }
      if (st.returnedLine === ln && (st.status === "returned" || st.status === "base_case") && f.return_val) {
        annots.push(`<span class="annot-badge annot-ret">↩ returns ${esc(f.return_val.repr)}</span>`);
      }

      row.innerHTML = `
        <div class="ln-col">${ln}</div>
        <div class="code-content-col">
          <div class="code-text">${highlightPython(lineObj.code || " ")}</div>
          ${annots.length ? `<div class="line-annots">${annots.join("")}</div>` : ""}
        </div>
      `;
      codeBody.appendChild(row);
      lineEls.set(ln, row);
    }
    el.appendChild(codeBody);

    // Call chip interaction
    codeBody.addEventListener("mouseover", (e) => {
      const chip = e.target.closest(".call-chip");
      if (!chip) return;
      const cid = Number(chip.dataset.childId);
      if (hoveredEdgeChildId !== cid) {
        hoveredEdgeChildId = cid;
        highlightEdgePair(cid);
      }
    });
    codeBody.addEventListener("mouseout", (e) => {
      if (e.target.closest(".call-chip")) {
        hoveredEdgeChildId = null;
        highlightEdgePair(null);
      }
    });
    codeBody.addEventListener("click", (e) => {
      const chip = e.target.closest(".call-chip");
      if (chip) {
        e.stopPropagation();
        const cid = Number(chip.dataset.childId);
        selectFrame(cid, true);
        return;
      }
      selectFrame(f.frame_id);
    });

    // State Footer (skip in compact mode unless selected/active)
    const displayState = (selectedPass !== null && mode === "full")
      ? (Array.from(st.lineRecords.values()).flat().filter(r => r.passIdx === selectedPass).sort((a, b) => a.step - b.step).pop()?.state || st.state)
      : st.state;
    const stateEntries = Object.entries(displayState || {});
    if (stateEntries.length && (!compactMode || f.frame_id === selectedFrameId || f.frame_id === viewState.activeFrameId)) {
      const footer = document.createElement("div");
      footer.className = "state-footer";
      const kvItems = [];
      const grids = [];
      for (const [k, v] of stateEntries) {
        if (v && typeof v === "object" && v._t === "grid") {
          grids.push([k, v]);
        } else {
          const chg = st.prevDiffVars.has(k) ? "changed" : "";
          kvItems.push(`<span class="state-kv ${chg}"><span class="sk">${esc(k)}</span>=<span class="sv">${esc(formatSnap(v, 38))}</span></span>`);
        }
      }
      if (kvItems.length) {
        const kvWrap = document.createElement("div");
        kvWrap.className = "state-kv-list";
        kvWrap.innerHTML = kvItems.join("");
        footer.appendChild(kvWrap);
      }
      for (const [gName, gVal] of grids) {
        const gw = document.createElement("div");
        gw.className = "mini-grid-wrap";
        const cols = gVal.rows[0].length;
        const cells = gVal.rows.flat().map(cell => {
          const txt = typeof cell === "string" ? cell : formatSnapInner(cell);
          const qCls = txt === "Q" ? "queen" : "";
          return `<div class="mini-cell ${qCls}">${esc(txt)}</div>`;
        }).join("");
        gw.innerHTML = `<span class="mini-grid-name">${esc(gName)}:</span><div class="mini-grid" style="grid-template-columns: repeat(${cols}, minmax(17px, auto));">${cells}</div>`;
        footer.appendChild(gw);
      }
      el.appendChild(footer);
    }

    el._lineEls = lineEls;
    return el;
  }

  // Reingold-Tilford style layout on measured cards
  function layoutAndDrawEdges(viewState) {
    const H_GAP = 72;
    const V_GAP = 84;

    const visibleIds = Array.from(viewState.visibleFrames.keys()).filter(id => isSubtreeVisible(id, viewState.visibleFrames));
    const cardEls = new Map();
    for (const id of visibleIds) {
      const card = cardsLayer.querySelector(`.frame-card[data-frame-id="${id}"]`);
      if (card) cardEls.set(id, card);
    }

    // Measure card sizes & line Y offsets
    const dims = new Map();
    for (const [id, card] of cardEls.entries()) {
      const lineOffsets = new Map();
      if (card._lineEls) {
        for (const [ln, row] of card._lineEls.entries()) {
          lineOffsets.set(ln, row.offsetTop + row.offsetHeight / 2);
        }
      }
      dims.set(id, {
        w: card.offsetWidth,
        h: card.offsetHeight,
        lineOffsets,
      });
    }

    function visChildren(id) {
      return (TRACE.frames[id].children || []).filter(cid => dims.has(cid));
    }

    const subtreeW = new Map();
    function calcSubtreeW(id) {
      const d = dims.get(id);
      const kids = visChildren(id);
      if (!kids.length) {
        subtreeW.set(id, d.w);
        return d.w;
      }
      let sum = 0;
      for (const cid of kids) sum += calcSubtreeW(cid);
      sum += (kids.length - 1) * H_GAP;
      const w = Math.max(d.w, sum);
      subtreeW.set(id, w);
      return w;
    }

    const pos = new Map();
    function assignPos(id, leftX, topY) {
      const d = dims.get(id);
      const sw = subtreeW.get(id);
      const kids = visChildren(id);
      let x = leftX + (sw - d.w) / 2;
      if (kids.length) {
        let curX = leftX;
        const kidTotal = kids.reduce((acc, c) => acc + subtreeW.get(c), 0) + (kids.length - 1) * H_GAP;
        if (kidTotal < sw) curX += (sw - kidTotal) / 2;
        const kidCenters = [];
        for (const cid of kids) {
          assignPos(cid, curX, topY + d.h + V_GAP);
          const kp = pos.get(cid);
          kidCenters.push(kp.x + kp.w / 2);
          curX += subtreeW.get(cid) + H_GAP;
        }
        const midKids = (kidCenters[0] + kidCenters[kidCenters.length - 1]) / 2;
        x = midKids - d.w / 2;
      }
      pos.set(id, { x, y: topY, w: d.w, h: d.h, lineOffsets: d.lineOffsets });
    }

    const visRoots = TRACE.roots.filter(r => dims.has(r));
    let cursorX = 64;
    for (const rid of visRoots) {
      calcSubtreeW(rid);
      assignPos(rid, cursorX, 56);
      cursorX += subtreeW.get(rid) + H_GAP * 1.4;
    }

    // Normalize positive coords & compute bounds
    let minX = Infinity, maxX = 0, maxY = 0;
    for (const p of pos.values()) {
      minX = Math.min(minX, p.x);
      maxX = Math.max(maxX, p.x + p.w);
      maxY = Math.max(maxY, p.y + p.h);
    }
    if (!Number.isFinite(minX)) minX = 64;
    const shiftX = minX < 64 ? (64 - minX) : 0;
    for (const [id, p] of pos.entries()) {
      p.x += shiftX;
      const card = cardEls.get(id);
      if (card) {
        card.style.left = p.x + "px";
        card.style.top = p.y + "px";
      }
    }
    nodePositions = pos;
    worldBounds = { w: Math.max(1200, maxX + shiftX + 140), h: Math.max(800, maxY + 140) };

    // Draw SVG Call + Return Arrows
    edgeSvg.setAttribute("width", worldBounds.w);
    edgeSvg.setAttribute("height", worldBounds.h);

    let svgHtml = `
      <defs>
        <marker id="arrow-call" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#58a6ff"></path>
        </marker>
        <marker id="arrow-call-cache" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#bc8cff"></path>
        </marker>
        <marker id="arrow-ret" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#3fb950"></path>
        </marker>
        <marker id="arrow-ret-cache" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#bc8cff"></path>
        </marker>
      </defs>
    `;

    const edgeParts = [];
    for (const id of visibleIds) {
      const f = TRACE.frames[id];
      const cp = pos.get(id);
      if (f.parent_id === null || f.parent_id === undefined) continue;
      const pp = pos.get(f.parent_id);
      if (!pp || !cp) continue;

      const siblings = visChildren(f.parent_id);
      const sibIdx = siblings.indexOf(id);
      const lineY = pp.y + (pp.lineOffsets.get(f.parent_call_line) ?? (pp.h - 24));
      const pCenter = pp.x + pp.w / 2;
      const cCenter = cp.x + cp.w / 2;
      const isCentered = Math.abs(cCenter - pCenter) <= 85;
      const goLeft = !isCentered && cCenter < pCenter;

      // Stagger gutter offset per child so sibling arrows never overlap
      const lane = 16 + (sibIdx % 5) * 11;
      const startX = goLeft ? pp.x : (pp.x + pp.w);
      const startY = lineY - 3;
      const outX = goLeft ? (startX - lane) : (startX + lane);
      const targetX = cCenter - 10;
      const targetY = cp.y - 2;
      const midY = pp.y + pp.h + 26 + (sibIdx % 4) * 8;

      const callD = `M ${startX} ${startY} C ${outX} ${startY}, ${outX} ${midY}, ${(outX + targetX) / 2} ${midY} S ${targetX} ${targetY - 26}, ${targetX} ${targetY}`;
      const isHotCall = viewState.activeCallEdge && viewState.activeCallEdge.childId === id;
      const cacheCls = f.is_cache_hit ? "edge-cache" : "";
      const markerCall = f.is_cache_hit ? "url(#arrow-call-cache)" : "url(#arrow-call)";

      edgeParts.push(
        `<g class="edge-group" data-edge-child="${id}">` +
        `<path class="edge-path edge-call ${cacheCls} ${isHotCall ? "edge-hot" : ""}" d="${callD}" marker-end="${markerCall}"></path>` +
        `<path class="interactive-hit" stroke="transparent" stroke-width="14" fill="none" d="${callD}"></path>` +
        `</g>`
      );

      // Return arrow when child has returned (or in full view)
      const childSt = viewState.visibleFrames.get(id);
      const hasReturned = mode === "full" || (childSt && (childSt.status === "returned" || childSt.status === "base_case" || childSt.status === "cache_hit"));
      if (hasReturned && f.return_val) {
        const retLineY = f.return_line && cp.lineOffsets.has(f.return_line)
          ? (cp.y + cp.lineOffsets.get(f.return_line))
          : (cp.y + (f.is_cache_hit ? cp.h * 0.65 : cp.h - 28));
        const rStartX = isCentered ? (cp.x + cp.w) : (goLeft ? (cp.x + cp.w) : cp.x);
        const rStartY = retLineY;
        const rEndX = startX;
        const rEndY = lineY + 6;
        const rMidY = pp.y + pp.h + 44 + (sibIdx % 4) * 9;

        let retD;
        if (isCentered) {
          const gutterX = Math.max(pp.x + pp.w, cp.x + cp.w) + lane + 22;
          retD = `M ${rStartX} ${rStartY} C ${gutterX} ${rStartY}, ${gutterX} ${rEndY}, ${rEndX + 2} ${rEndY}`;
        } else {
          retD = goLeft
            ? `M ${rStartX} ${rStartY} C ${rStartX + 26} ${rStartY}, ${rStartX + 28} ${rMidY}, ${(rStartX + rEndX) / 2 + 10} ${rMidY} C ${rEndX - lane - 18} ${rMidY}, ${rEndX - lane - 18} ${rEndY}, ${rEndX - 2} ${rEndY}`
            : `M ${rStartX} ${rStartY} C ${rStartX - 26} ${rStartY}, ${rStartX - 28} ${rMidY}, ${(rStartX + rEndX) / 2 - 10} ${rMidY} C ${rEndX + lane + 18} ${rMidY}, ${rEndX + lane + 18} ${rEndY}, ${rEndX + 2} ${rEndY}`;
        }

        const isHotRet = viewState.activeRetEdge && viewState.activeRetEdge.childId === id;
        const markerRet = f.is_cache_hit ? "url(#arrow-ret-cache)" : "url(#arrow-ret)";
        const retText = "↩ " + formatSnap(f.return_val.snap, 18);
        const pillW = Math.max(44, retText.length * 6.8 + 14);
        const lx = isCentered ? (Math.max(pp.x + pp.w, cp.x + cp.w) + lane + 26) : (cCenter + 16);
        const ly = isCentered ? ((rStartY + rEndY) / 2) : (cp.y - 16);

        edgeParts.push(
          `<g class="edge-group" data-edge-child="${id}">` +
          `<path class="edge-path edge-ret ${cacheCls} ${isHotRet ? "edge-hot" : ""}" d="${retD}" marker-end="${markerRet}"></path>` +
          `<path class="interactive-hit" stroke="transparent" stroke-width="14" fill="none" d="${retD}"></path>` +
          `<g class="edge-label-group" transform="translate(${lx}, ${ly})">` +
            `<rect class="edge-label-bg" x="${-pillW / 2}" y="-10" width="${pillW}" height="20" fill="${f.is_cache_hit ? "#1e1633" : "#0e2217"}" stroke="${f.is_cache_hit ? "#bc8cff" : "#3fb950"}"></rect>` +
            `<text class="edge-label-text" fill="${f.is_cache_hit ? "#d2a8ff" : "#7ee787"}">${esc(retText)}</text>` +
          `</g>` +
          `</g>`
        );
      }
    }

    edgeSvg.innerHTML = svgHtml + edgeParts.join("");
    edgeSvg.querySelectorAll(".edge-group").forEach(g => {
      const cid = Number(g.dataset.edgeChild);
      g.addEventListener("mouseenter", () => highlightEdgePair(cid));
      g.addEventListener("mouseleave", () => highlightEdgePair(null));
      g.addEventListener("click", (e) => {
        e.stopPropagation();
        selectFrame(cid, true);
      });
    });

    drawMinimap(viewState);
  }

  function highlightEdgePair(childId) {
    edgeSvg.querySelectorAll(".edge-group").forEach(g => {
      const gid = Number(g.dataset.edgeChild);
      g.querySelectorAll(".edge-path").forEach(p => {
        p.classList.remove("edge-dim", "edge-hot");
        if (childId !== null) {
          if (gid === childId) p.classList.add("edge-hot");
          else p.classList.add("edge-dim");
        }
      });
      g.style.opacity = childId !== null && gid !== childId ? "0.2" : "1";
    });
    cardsLayer.querySelectorAll(".call-chip").forEach(ch => {
      ch.classList.toggle("hot", childId !== null && Number(ch.dataset.childId) === childId);
    });
  }

  function renderInspector(viewState) {
    const fid = selectedFrameId ?? viewState.activeFrameId ?? TRACE.roots[0];
    if (fid === null || fid === undefined || !TRACE.frames[fid]) {
      inspBody.innerHTML = "<div style='color:var(--text-dim);font-size:12px;'>No frame selected.</div>";
      return;
    }
    const f = TRACE.frames[fid];
    const st = viewState.visibleFrames.get(fid);
    inspTitle.textContent = `Frame #${fid} — ${f.func_name}()`;

    // Call stack chain from root
    const chain = [];
    let cur = f;
    while (cur) {
      chain.unshift(cur);
      cur = (cur.parent_id !== null && cur.parent_id !== undefined) ? TRACE.frames[cur.parent_id] : null;
    }
    const stackHtml = chain.map(cf => `
      <div class="stack-item ${cf.frame_id === fid ? "active" : ""}" data-jump-frame="${cf.frame_id}">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">#${cf.frame_id} ${esc(cf.call_label)}</span>
        <span style="color:${cf.is_cache_hit ? "var(--violet)" : "var(--emerald)"};max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex-shrink:0;">${cf.return_val ? "↩ " + esc(cf.return_val.repr) : "..."}</span>
      </div>
    `).join("");

    // Variable table
    const stateObj = st ? st.state : f.final_state;
    const varRows = Object.entries(stateObj || {}).map(([k, v]) => {
      const chg = st && st.prevDiffVars.has(k) ? "changed" : "";
      return `<tr class="${chg}"><td>${esc(k)}</td><td>${esc(formatSnap(v, 220))}</td></tr>`;
    }).join("");

    let retHtml = "";
    if (f.return_val) {
      retHtml = `<div><div class="insp-sec-title">Return Value</div><div class="annot-badge annot-ret">↩ ${esc(f.return_val.repr)}</div></div>`;
    }
    if (f.error_msg) {
      retHtml += `<div><div class="insp-sec-title">Error</div><div class="annot-badge pill-err">${esc(f.error_msg)}</div></div>`;
    }
    const jumpBtns = `
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button class="btn" id="btnJumpEntry" style="font-size:11px;padding:3px 8px;">Step to Entry (#${f.entry_step})</button>
        ${f.exit_step !== null && f.exit_step !== undefined ? `<button class="btn" id="btnJumpExit" style="font-size:11px;padding:3px 8px;">Step to Return (#${f.exit_step})</button>` : ""}
      </div>
    `;

    const stdoutHtml = TRACE.stdout
      ? `<div><div class="insp-sec-title">Captured stdout</div><div class="stdout-box">${esc(TRACE.stdout)}</div></div>`
      : "";

    const perFnRows = (TRACE.stats && TRACE.stats.per_function ? TRACE.stats.per_function : []).map(pf => `
      <tr>
        <td>${esc(pf.name)}()</td>
        <td>${pf.total} total (${pf.executed} exec${pf.cached ? `, ${pf.cached} ⚡` : ""}, ${pf.base_cases} base)</td>
      </tr>
    `).join("");

    inspBody.innerHTML = `
      ${jumpBtns}
      <div>
        <div class="insp-sec-title">Call Stack (${chain.length} deep)</div>
        ${stackHtml}
      </div>
      ${retHtml}
      <div>
        <div class="insp-sec-title">Variables & Tracked State</div>
        ${varRows ? `<table class="var-table"><tbody>${varRows}</tbody></table>` : `<div style="color:var(--text-dim);font-size:11px;">No local variables captured.</div>`}
      </div>
      ${perFnRows ? `<div><div class="insp-sec-title">Recursion Summary by Function</div><table class="var-table"><tbody>${perFnRows}</tbody></table></div>` : ""}
      ${stdoutHtml}
    `;

    document.getElementById("btnJumpEntry")?.addEventListener("click", () => { stopPlay(); setStepMode(f.entry_step, true); });
    document.getElementById("btnJumpExit")?.addEventListener("click", () => { stopPlay(); setStepMode(f.exit_step, true); });

    inspBody.querySelectorAll("[data-jump-frame]").forEach(el => {
      el.addEventListener("click", () => selectFrame(Number(el.dataset.jumpFrame), true));
    });
  }

  function updateNarrative(viewState) {
    if (mode === "full") {
      narrative.textContent = "Full Tree View — each card is a live copy of the function code. Hover any call chip or arrow to spotlight its call & return path.";
      return;
    }
    const ev = TRACE.events[viewState.limit];
    if (!ev) return;
    const f = TRACE.frames[ev.frame_id];
    if (ev.kind === "enter") {
      narrative.textContent = `Step ${ev.step}: Entered Frame #${f.frame_id} ${f.call_label}`;
    } else if (ev.kind === "cache_hit") {
      narrative.textContent = `Step ${ev.step}: ⚡ Cache Hit on Frame #${f.frame_id} ${f.call_label} → immediately returned ${ev.return_val.repr}`;
    } else if (ev.kind === "call_spawn") {
      narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} line ${ev.lineno} calls ${ev.call_expr} → spawning Frame #${ev.child_id}`;
    } else if (ev.kind === "child_return") {
      narrative.textContent = `Step ${ev.step}: Frame #${ev.child_id} returned ${ev.return_val.repr} back to Frame #${f.frame_id} line ${ev.lineno}`;
    } else if (ev.kind === "line_exec") {
      if (ev.cond) {
        narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} line ${ev.lineno} checked ${ev.cond.text}${ev.cond.is_base_case ? " [BASE CASE]" : ""}`;
      } else if (ev.diffs && ev.diffs.length) {
        narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} line ${ev.lineno} updated ${ev.diffs.map(d => d.text).join("; ")}`;
      } else {
        narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} executed line ${ev.lineno}`;
      }
    } else if (ev.kind === "return") {
      narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} ${f.func_name}() returns ${ev.return_val.repr}${ev.is_base_case ? " (base case)" : ""}`;
    } else if (ev.kind === "error") {
      narrative.textContent = `Step ${ev.step}: Frame #${f.frame_id} raised ${ev.error_msg}`;
    }
  }

  function renderAll(autoCenterActive = false) {
    const viewState = computeViewState(currentStep);

    // Controls state
    document.getElementById("btnModeFull").classList.toggle("active", mode === "full");
    document.getElementById("btnModeStep").classList.toggle("active", mode === "step");
    stepSlider.max = Math.max(0, TRACE.events.length - 1);
    stepSlider.value = currentStep;
    stepCounter.textContent = mode === "full"
      ? `All (${TRACE.events.length})`
      : `${currentStep + 1} / ${TRACE.events.length}`;
    document.getElementById("btnPrev").disabled = mode === "step" && currentStep <= 0;
    document.getElementById("btnStart").disabled = mode === "step" && currentStep <= 0;
    document.getElementById("btnNext").disabled = mode === "step" && currentStep >= TRACE.events.length - 1;
    document.getElementById("btnEnd").disabled = mode === "step" && currentStep >= TRACE.events.length - 1;

    cardsLayer.innerHTML = "";
    for (const [id, st] of viewState.visibleFrames.entries()) {
      if (!isSubtreeVisible(id, viewState.visibleFrames)) continue;
      cardsLayer.appendChild(renderFrameCard(st, viewState));
    }

    layoutAndDrawEdges(viewState);
    renderInspector(viewState);
    updateNarrative(viewState);

    if (autoCenterActive && viewState.activeFrameId !== null) {
      ensureFrameInView(viewState.activeFrameId);
    }
  }

  function applyTransform() {
    world.style.transform = `translate(${panX}px, ${panY}px) scale(${scale})`;
    zoomLabel.textContent = Math.round(scale * 100) + "%";
    drawMinimap();
  }

  function fitTree() {
    const vr = viewport.getBoundingClientRect();
    if (!nodePositions.size) return;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const p of nodePositions.values()) {
      minX = Math.min(minX, p.x);
      minY = Math.min(minY, p.y);
      maxX = Math.max(maxX, p.x + p.w);
      maxY = Math.max(maxY, p.y + p.h);
    }
    const tw = maxX - minX + 100;
    const th = maxY - minY + 100;
    scale = Math.min(1.0, Math.max(0.14, Math.min(vr.width / tw, vr.height / th)));
    panX = (vr.width - (maxX - minX) * scale) / 2 - minX * scale;
    panY = Math.max(24, (vr.height - (maxY - minY) * scale) / 2 - minY * scale);
    applyTransform();
  }

  function centerFrame(frameId) {
    const p = nodePositions.get(frameId);
    if (!p) return;
    const vr = viewport.getBoundingClientRect();
    if (scale < 0.55) scale = 0.85;
    panX = vr.width / 2 - (p.x + p.w / 2) * scale;
    panY = vr.height / 2 - (p.y + p.h / 2) * scale;
    applyTransform();
  }

  function ensureFrameInView(frameId) {
    const p = nodePositions.get(frameId);
    if (!p) return;
    const vr = viewport.getBoundingClientRect();
    const sx = p.x * scale + panX;
    const sy = p.y * scale + panY;
    const sw = p.w * scale;
    const sh = p.h * scale;
    if (sx < 30 || sy < 30 || sx + sw > vr.width - 30 || sy + sh > vr.height - 30) {
      centerFrame(frameId);
    }
  }

  function selectFrame(frameId, center = false) {
    selectedFrameId = frameId;
    renderAll();
    if (center) centerFrame(frameId);
  }

  function drawMinimap() {
    const ctx = minimapCanvas.getContext("2d");
    const mw = minimap.clientWidth;
    const mh = minimap.clientHeight;
    minimapCanvas.width = mw;
    minimapCanvas.height = mh;
    ctx.clearRect(0, 0, mw, mh);

    const sx = mw / worldBounds.w;
    const sy = mh / worldBounds.h;
    const s = Math.min(sx, sy);

    for (const [id, p] of nodePositions.entries()) {
      const f = TRACE.frames[id];
      ctx.fillStyle = id === selectedFrameId ? "#58a6ff" : f.is_cache_hit ? "#bc8cff" : f.hit_base_case ? "#3fb950" : "#3b4d6e";
      ctx.fillRect(p.x * s, p.y * s, Math.max(3, p.w * s), Math.max(3, p.h * s));
    }

    const vr = viewport.getBoundingClientRect();
    const vx = (-panX / scale) * s;
    const vy = (-panY / scale) * s;
    const vw = (vr.width / scale) * s;
    const vh = (vr.height / scale) * s;
    ctx.strokeStyle = "#39d0d8";
    ctx.lineWidth = 1.5;
    ctx.strokeRect(vx, vy, vw, vh);
  }

  // Playback helpers
  function stopPlay() {
    playing = false;
    if (playTimer) clearInterval(playTimer);
    playTimer = null;
    document.getElementById("btnPlay").textContent = "▶ Play";
  }
  function isEventHidden(ev) {
    if (showCached || !ev) return false;
    return ev.kind === "cache_hit" || ((ev.kind === "call_spawn" || ev.kind === "child_return") && !!ev.is_cache_hit);
  }
  function nextVisibleStep(fromIdx) {
    for (let i = fromIdx + 1; i < TRACE.events.length; i++) {
      if (!isEventHidden(TRACE.events[i])) return i;
    }
    return fromIdx;
  }
  function prevVisibleStep(fromIdx) {
    for (let i = fromIdx - 1; i >= 0; i--) {
      if (!isEventHidden(TRACE.events[i])) return i;
    }
    return fromIdx;
  }
  function setStepMode(stepIdx, autoCenter = true) {
    mode = "step";
    currentStep = Math.max(0, Math.min(TRACE.events.length - 1, stepIdx));
    const ev = TRACE.events[currentStep];
    if (ev && ev.frame_id !== undefined) {
      selectedFrameId = ev.frame_id;
    }
    renderAll(autoCenter);
  }
  function togglePlay() {
    if (playing) { stopPlay(); return; }
    if (mode !== "step") {
      mode = "step";
      if (currentStep >= TRACE.events.length - 1) currentStep = 0;
    }
    playing = true;
    document.getElementById("btnPlay").textContent = "⏸ Pause";
    playTimer = setInterval(() => {
      const nxt = nextVisibleStep(currentStep);
      if (nxt === currentStep) { stopPlay(); return; }
      setStepMode(nxt, true);
    }, 520);
  }

  // Stats & Warning init
  const stats = TRACE.stats || {};
  const totalCalls = stats.total_frames ?? TRACE.frames.length;
  const cachedCalls = stats.cache_hits ?? 0;
  const execCalls = stats.executed_calls ?? (totalCalls - cachedCalls);
  const uniqueStates = stats.unique_states ?? execCalls;

  const chips = [
    { text: `Calls: ${totalCalls}`, title: `Total calls: ${totalCalls} (${execCalls} executed, ${cachedCalls} cached)` },
    { text: `Exec: ${execCalls}`, title: "Non-cached calls whose function body executed" },
  ];
  if (cachedCalls > 0) {
    chips.push({ text: `Cached: ${cachedCalls}`, title: "Memoized @cache / @lru_cache hits", style: "color:var(--violet);border-color:rgba(188,140,255,0.45);" });
  }
  chips.push(
    { text: `Unique: ${uniqueStates}`, title: "Distinct (function, arguments) states" },
    { text: `Base: ${stats.base_cases ?? 0}`, title: "Base-case returns reached" },
    { text: `Depth: ${stats.max_depth ?? 0}`, title: "Maximum call stack depth" },
    { text: `Steps: ${stats.total_steps ?? TRACE.events.length}`, title: "Total traced execution steps" }
  );
  statsRow.innerHTML = chips.map(c => `<span class="stat-chip" title="${esc(c.title)}" ${c.style ? `style="${c.style}"` : ""}>${esc(c.text)}</span>`).join("") +
    (TRACE.final_result ? `<span class="stat-chip result" title="${esc(TRACE.final_result.repr)}">Result: ${esc(TRACE.final_result.repr)}</span>` : "");

  const btnToggleCached = document.getElementById("btnToggleCached");
  function syncCachedBtn() {
    btnToggleCached.textContent = showCached ? `⚡ Cached (${cachedCalls}): ON` : `⚡ Cached (${cachedCalls}): OFF`;
    btnToggleCached.classList.toggle("active-toggle", showCached);
    btnToggleCached.disabled = cachedCalls === 0;
  }
  function toggleCachedCalls() {
    if (cachedCalls === 0) return;
    showCached = !showCached;
    if (!showCached && selectedFrameId !== null && TRACE.frames[selectedFrameId]?.is_cache_hit) {
      selectedFrameId = TRACE.frames[selectedFrameId].parent_id ?? TRACE.roots[0] ?? null;
    }
    syncCachedBtn();
    renderAll();
  }
  syncCachedBtn();

  if (TRACE.truncated) {
    warnSlot.innerHTML = `<span class="warn-banner">${esc(TRACE.truncation_reason || "Trace truncated")}</span>`;
  } else if (TRACE.top_error) {
    warnSlot.innerHTML = `<span class="warn-banner">${esc(TRACE.top_error)}</span>`;
  }

  // Event wiring
  document.getElementById("btnModeFull").addEventListener("click", () => { stopPlay(); mode = "full"; renderAll(); });
  document.getElementById("btnModeStep").addEventListener("click", () => {
    stopPlay();
    if (currentStep >= TRACE.events.length - 1) currentStep = 0;
    setStepMode(currentStep, true);
  });
  document.getElementById("btnStart").addEventListener("click", () => { stopPlay(); setStepMode(0, true); });
  document.getElementById("btnPrev").addEventListener("click", () => { stopPlay(); setStepMode(prevVisibleStep(currentStep), true); });
  document.getElementById("btnNext").addEventListener("click", () => {
    stopPlay();
    if (mode === "full") setStepMode(0, true);
    else setStepMode(nextVisibleStep(currentStep), true);
  });
  document.getElementById("btnEnd").addEventListener("click", () => { stopPlay(); setStepMode(TRACE.events.length - 1, true); });
  document.getElementById("btnPlay").addEventListener("click", togglePlay);
  stepSlider.addEventListener("input", (e) => { stopPlay(); setStepMode(Number(e.target.value), true); });

  document.getElementById("btnNextBase").addEventListener("click", () => {
    stopPlay();
    const start = mode === "full" ? 0 : currentStep + 1;
    const hit = TRACE.events.find((e, idx) => idx >= start && !isEventHidden(e) && (e.kind === "cache_hit" || (e.kind === "return" && e.is_base_case)));
    if (hit) setStepMode(hit.step, true);
  });
  document.getElementById("btnNextRet").addEventListener("click", () => {
    stopPlay();
    const start = mode === "full" ? 0 : currentStep + 1;
    const hit = TRACE.events.find((e, idx) => idx >= start && !isEventHidden(e) && e.kind === "child_return");
    if (hit) setStepMode(hit.step, true);
  });

  document.getElementById("btnFit").addEventListener("click", fitTree);
  document.getElementById("btnCompact").addEventListener("click", (e) => {
    compactMode = !compactMode;
    e.currentTarget.classList.toggle("active-toggle", compactMode);
    renderAll();
  });
  btnToggleCached.addEventListener("click", toggleCachedCalls);
  document.getElementById("btnToggleInsp").addEventListener("click", () => {
    document.body.classList.toggle("inspector-collapsed");
    drawMinimap();
  });
  window.addEventListener("resize", drawMinimap);
  document.getElementById("btnCenterSelected").addEventListener("click", () => {
    if (selectedFrameId !== null) centerFrame(selectedFrameId);
  });
  document.getElementById("searchBox").addEventListener("input", (e) => {
    searchQuery = e.target.value.trim().toLowerCase();
    renderAll();
  });

  // Pan & Zoom on viewport
  let isPanning = false, dragStartX = 0, dragStartY = 0, startPanX = 0, startPanY = 0;
  viewport.addEventListener("mousedown", (e) => {
    if (e.target.closest(".frame-card")) return;
    isPanning = true;
    viewport.classList.add("panning");
    dragStartX = e.clientX;
    dragStartY = e.clientY;
    startPanX = panX;
    startPanY = panY;
  });
  window.addEventListener("mousemove", (e) => {
    if (!isPanning) return;
    panX = startPanX + (e.clientX - dragStartX);
    panY = startPanY + (e.clientY - dragStartY);
    applyTransform();
  });
  window.addEventListener("mouseup", () => {
    isPanning = false;
    viewport.classList.remove("panning");
  });

  viewport.addEventListener("wheel", (e) => {
    e.preventDefault();
    const vr = viewport.getBoundingClientRect();
    const mx = e.clientX - vr.left;
    const my = e.clientY - vr.top;
    const factor = e.deltaY < 0 ? 1.12 : 0.89;
    const nextScale = Math.min(2.2, Math.max(0.12, scale * factor));
    panX = mx - (mx - panX) * (nextScale / scale);
    panY = my - (my - panY) * (nextScale / scale);
    scale = nextScale;
    applyTransform();
  }, { passive: false });

  document.getElementById("btnZoomIn").addEventListener("click", () => {
    scale = Math.min(2.2, scale * 1.2);
    applyTransform();
  });
  document.getElementById("btnZoomOut").addEventListener("click", () => {
    scale = Math.max(0.12, scale / 1.2);
    applyTransform();
  });
  document.getElementById("btnZoomReset").addEventListener("click", () => {
    scale = 1;
    applyTransform();
  });

  minimap.addEventListener("click", (e) => {
    const mr = minimap.getBoundingClientRect();
    const s = Math.min(minimap.clientWidth / worldBounds.w, minimap.clientHeight / worldBounds.h);
    const wx = (e.clientX - mr.left) / s;
    const wy = (e.clientY - mr.top) / s;
    const vr = viewport.getBoundingClientRect();
    panX = vr.width / 2 - wx * scale;
    panY = vr.height / 2 - wy * scale;
    applyTransform();
  });

  window.addEventListener("keydown", (e) => {
    if (document.activeElement && document.activeElement.tagName === "INPUT") return;
    if (e.key === "ArrowRight") { e.preventDefault(); stopPlay(); setStepMode(mode === "full" ? 0 : nextVisibleStep(currentStep), true); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); stopPlay(); setStepMode(prevVisibleStep(currentStep), true); }
    else if (e.key === " ") { e.preventDefault(); togglePlay(); }
    else if (e.key.toLowerCase() === "f") { fitTree(); }
    else if (e.key.toLowerCase() === "h") { toggleCachedCalls(); }
    else if (e.key.toLowerCase() === "m") {
      stopPlay();
      if (mode === "full") setStepMode(0, true);
      else { mode = "full"; renderAll(); }
    }
  });

  // Initial render + fit
  renderAll();
  fitTree();
})();
</script>
</body>
</html>
"""


def _safe_json_for_html(data: Dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False)
    return raw.replace("</", "<\\/")


def _html_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_html(trace_data: Dict[str, Any]) -> str:
    """Render trace output dictionary into a standalone interactive HTML document."""
    title = _html_escape(str(trace_data.get("title") or "Recursion Visualizer"))
    payload = _safe_json_for_html(trace_data)
    return _HTML_TEMPLATE.replace("__PAGE_TITLE__", title).replace("__TRACE_JSON__", payload)


def visualize_to_html(
    trace_data: Dict[str, Any],
    output_path: str = "recursion_trace.html",
    *,
    open_browser: bool = True,
) -> str:
    """Write interactive HTML visualization to ``output_path`` and optionally open it."""
    abs_path = os.path.abspath(output_path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    html = render_html(trace_data)
    with open(abs_path, "w", encoding="utf-8") as f:
        f.write(html)
    if open_browser:
        webbrowser.open(f"file:///{abs_path.replace(os.sep, '/')}")
    return abs_path
