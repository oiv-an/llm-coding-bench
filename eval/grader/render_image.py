#!/usr/bin/env python3
"""Render a high-DPI PNG card of the benchmark leaderboard using headless Chrome.

Usage: python3 eval/grader/render_image.py [--stage N] [--highlight LABEL] [--out PATH]
Default output: results/LEADERBOARD.png (or stageN/results/LEADERBOARD.png).
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import tempfile

try:
    from leaderboard import TASKS, load_runs, stage_paths
except ImportError:
    from leaderboard import RESULTS as _RESULTS, TASKS, load_runs as _load_runs

    def stage_paths(stage):
        return _RESULTS, "results/", "LEADERBOARD"

    def load_runs(results):
        return _load_runs()

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "google-chrome",
    "chromium",
]


def find_chrome():
    for c in CHROME_CANDIDATES:
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
        found = shutil.which(c)
        if found:
            return found
    return None


def score_class(val):
    if val >= 100:
        return "c-100"
    if val >= 95:
        return "c-95"
    if val >= 85:
        return "c-85"
    if val >= 70:
        return "c-70"
    if val >= 50:
        return "c-50"
    return "c-low"


def build_html(models, stage, highlight=None):
    stage_badge = f"Stage {stage}" if stage > 1 else "10 задач по возрастанию сложности"
    rows_html = []
    for idx, r in enumerate(models, 1):
        is_hi = highlight and r["label"] == highlight
        tr_cls = ' class="row-hi"' if is_hi else ""
        rank_cls = f" rank-{idx}" if idx <= 3 else ""
        cells = []
        for x in r["per"]:
            cls = score_class(x)
            cells.append(f'<td class="num task {cls}">{x}</td>')
        new_tag = '<span class="badge-new">NEW</span>' if is_hi else ""
        rows_html.append(
            f"<tr{tr_cls}>"
            f'<td class="rank{rank_cls}">{idx}</td>'
            f'<td class="model">{html.escape(r["label"])}{new_tag}</td>'
            f'<td class="num weighted">{r["weighted"]:.1f}%</td>'
            f'<td class="num plain">{r["plain"]:.1f}%</td>'
            f'<td class="num full">{r["full"]}/10</td>'
            + "".join(cells)
            + f'<td class="date">{html.escape(r["date"])}</td>'
            f"</tr>"
        )

    th_tasks = "".join(f'<th class="num task">{t}</th>' for t in TASKS)
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: #0b0f17;
    color: #e6edf3;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", system-ui, sans-serif;
    -webkit-font-smoothing: antialiased;
    width: fit-content;
  }}
  #wrap {{
    padding: 16px 18px;
    background: radial-gradient(120% 120% at 0% 0%, #131b2e 0%, #0b0f17 65%);
    width: fit-content;
  }}
  .card {{
    background: #111723;
    border: 1px solid #28354c;
    border-radius: 14px;
    padding: 20px 22px 18px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
  }}
  .header {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 20px;
    margin-bottom: 14px;
    padding-bottom: 12px;
    border-bottom: 1px solid #222d40;
  }}
  .title-wrap {{
    display: flex;
    align-items: center;
    gap: 12px;
  }}
  .title {{
    font-size: 21px;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #f8fafc;
  }}
  .pill {{
    font-size: 12.5px;
    font-weight: 600;
    color: #7dd3fc;
    background: rgba(56, 189, 248, 0.14);
    border: 1px solid rgba(56, 189, 248, 0.32);
    padding: 3px 10px;
    border-radius: 999px;
  }}
  .meta {{
    font-size: 13px;
    color: #9fb0c9;
    font-family: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
  }}
  table {{
    border-collapse: collapse;
    font-size: 14.5px;
    font-variant-numeric: tabular-nums;
  }}
  thead th {{
    text-align: left;
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #9fb0c9;
    padding: 7px 8px 9px;
    border-bottom: 1px solid #2a3852;
    white-space: nowrap;
  }}
  thead th.num {{ text-align: right; }}
  thead th.task {{ text-align: center; min-width: 38px; padding-left: 5px; padding-right: 5px; }}
  tbody tr {{
    border-bottom: 1px solid #1c2536;
  }}
  tbody tr:nth-child(even) {{
    background: rgba(255, 255, 255, 0.02);
  }}
  tbody tr:last-child {{
    border-bottom: none;
  }}
  tbody tr.row-hi {{
    background: rgba(56, 189, 248, 0.14) !important;
    box-shadow: inset 3px 0 0 #38bdf8;
  }}
  td {{
    padding: 8px 8px;
    white-space: nowrap;
  }}
  td.rank {{
    font-weight: 700;
    color: #94a3b8;
    text-align: right;
    width: 28px;
    padding-right: 10px;
  }}
  td.rank-1 {{ color: #fbbf24; }}
  td.rank-2 {{ color: #e2e8f0; }}
  td.rank-3 {{ color: #f59e0b; }}
  td.model {{
    font-family: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
    font-weight: 600;
    color: #f8fafc;
    padding-right: 14px;
  }}
  .badge-new {{
    display: inline-block;
    margin-left: 8px;
    padding: 2px 6px;
    font-size: 10.5px;
    font-weight: 800;
    color: #082f49;
    background: #38bdf8;
    border-radius: 4px;
    vertical-align: middle;
  }}
  td.num {{
    text-align: right;
    font-family: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
  }}
  td.weighted {{
    font-weight: 700;
    font-size: 15px;
    color: #ffffff;
    padding-left: 10px;
    padding-right: 12px;
  }}
  td.plain {{
    color: #cbd5e1;
    padding-right: 12px;
  }}
  td.full {{
    color: #e2e8f0;
    font-weight: 600;
    text-align: center;
    padding-right: 12px;
  }}
  td.task {{
    text-align: center;
    padding: 5px 5px;
    font-size: 13px;
    font-weight: 700;
  }}
  td.task.c-100 {{ color: #34d399; background: rgba(16, 185, 129, 0.14); }}
  td.task.c-95  {{ color: #86efac; background: rgba(34, 197, 94, 0.08); }}
  td.task.c-85  {{ color: #fde047; }}
  td.task.c-70  {{ color: #fb923c; }}
  td.task.c-50  {{ color: #f87171; background: rgba(248, 113, 113, 0.10); }}
  td.task.c-low {{ color: #ff6b6b; background: rgba(239, 68, 68, 0.18); }}
  td.date {{
    color: #94a3b8;
    font-size: 12.5px;
    font-family: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
    padding-left: 12px;
  }}
  .footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 12px;
    padding-top: 11px;
    border-top: 1px solid #222d40;
    font-size: 12px;
    color: #8fa1bc;
  }}
  .footer code {{
    color: #cbd5e1;
    font-weight: 600;
    font-family: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
  }}
</style>
</head>
<body>
<div id="wrap">
  <div class="card">
    <div class="header">
      <div class="title-wrap">
        <div class="title">LLM Coding Bench</div>
        <span class="pill">{html.escape(stage_badge)}</span>
      </div>
      <div class="meta">github.com/oiv-an/llm-coding-bench</div>
    </div>
    <table>
      <thead>
        <tr>
          <th class="num">#</th>
          <th>Модель</th>
          <th class="num">Взвеш.</th>
          <th class="num">Средн.</th>
          <th style="text-align:center;padding-right:14px">100%</th>
          {th_tasks}
          <th style="padding-left:16px">Дата</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
    <div class="footer">
      <div>Взвешенный балл: вес задачи = её номер (01..10) · ~330 скрытых проверок · автономный прогон без подсказок</div>
      <div><code>IVOL Code</code></div>
    </div>
  </div>
</div>
<script>
  const el = document.getElementById('wrap');
  document.title = Math.ceil(el.offsetWidth) + 'x' + Math.ceil(el.offsetHeight);
</script>
</body>
</html>
"""


def render_leaderboard_png(stage=1, out_path=None, highlight=None):
    chrome = find_chrome()
    if not chrome:
        print("render_image: Chrome not found, skipping PNG generation")
        return None

    results, _, _ = stage_paths(stage)
    rows = load_runs(results)
    models = [r for r in rows if not r["run"].endswith("reference-selftest")]
    if not models:
        return None
    models.sort(key=lambda r: (-r["weighted"], -r["plain"], r["label"]))

    if out_path is None:
        out_path = os.path.join(results, "LEADERBOARD.png")

    html_doc = build_html(models, stage, highlight=highlight)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(html_doc)
        tmp_html = tmp.name

    try:
        url = f"file://{tmp_html}"
        dom = subprocess.run(
            [chrome, "--headless", "--disable-gpu", "--dump-dom", "--window-size=2000,2000", url],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
        ).stdout
        m = re.search(r"<title>(\d+)x(\d+)</title>", dom)
        w, h = (int(m.group(1)), int(m.group(2))) if m else (1180, 680)

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        subprocess.run(
            [
                chrome,
                "--headless",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--window-size={w},{h}",
                "--force-device-scale-factor=2",
                f"--screenshot={os.path.abspath(out_path)}",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=25,
            check=True,
        )
        print(f"Leaderboard image saved: {out_path} ({w * 2}x{h * 2}px)")
        return out_path
    finally:
        if os.path.exists(tmp_html):
            os.remove(tmp_html)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, default=1)
    ap.add_argument("--highlight", default=None, help="Model label to highlight with a NEW badge")
    ap.add_argument("--out", default=None, help="Output PNG path")
    a = ap.parse_args()
    render_leaderboard_png(stage=a.stage, out_path=a.out, highlight=a.highlight)


if __name__ == "__main__":
    main()
