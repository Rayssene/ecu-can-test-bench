"""Build an HTML test report from the CSV results of the test runner.

Reads   tests/requirements.csv  (requirements and the test cases that verify them)
        results/can_report_*.csv (one file per test run)
Writes  docs/test_report.html   (summary, requirement coverage, response times, run history)

No extra libraries needed: the charts are plain SVG.

Usage:  python tools/make_report.py
"""
from __future__ import annotations

import csv
import html
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT_MS = 100.0  # REQ-10

GREEN, RED, GREY, BLUE = "#1a7f37", "#cf222e", "#8c959f", "#0f4c81"


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def load() -> tuple[list[dict], list[tuple[str, list[dict]]]]:
    reqs = read_csv(ROOT / "tests" / "requirements.csv")
    runs = [(p.stem.replace("can_report_", ""), read_csv(p))
            for p in sorted((ROOT / "results").glob("can_report_*.csv"))]
    if not runs:
        raise SystemExit("No results/can_report_*.csv found - run the test runner first.")
    return reqs, runs


def linked_tests(req: dict, all_ids: list[str]) -> list[str]:
    tc = req["test_cases"].split()
    if tc and tc[0] == "ALL_EXCEPT":
        return [t for t in all_ids if t not in tc[1:]]
    return tc


def requirement_status(req: dict, by_id: dict[str, dict]) -> tuple[str, list[str]]:
    ids = linked_tests(req, list(by_id))
    if req["req_id"] == "REQ-10":  # timing: every linked answer below the limit
        ok = all(float(by_id[t]["response_ms"]) < LIMIT_MS for t in ids if t in by_id)
    else:
        ok = all(by_id.get(t, {}).get("result") == "PASS" for t in ids)
    missing = [t for t in ids if t not in by_id]
    if missing:
        return "NOT RUN", ids
    return ("PASS" if ok else "FAIL"), ids


def badge(text: str) -> str:
    color = {"PASS": GREEN, "FAIL": RED}.get(text, GREY)
    return f'<span class="badge" style="background:{color}">{html.escape(text)}</span>'


def response_chart(rows: list[dict]) -> str:
    """Horizontal bars: response time per test case."""
    data = [(r["test_id"], float(r["response_ms"]), r["result"]) for r in rows]
    vmax = max(v for _, v, _ in data) * 1.25
    w, bar_h, gap, left, right = 640, 9, 5, 48, 70
    h = len(data) * (bar_h + gap) + 30
    scale = (w - left - right) / vmax
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Response time per test case">']
    for i, (tid, v, res) in enumerate(data):
        y = 10 + i * (bar_h + gap)
        color = (GREY if tid == "TC18" else BLUE) if res == "PASS" else RED  # TC18 = bus unplugged, not timed
        out.append(f'<text x="{left-6}" y="{y+bar_h-3}" text-anchor="end" class="ax">{tid}</text>')
        out.append(f'<rect x="{left}" y="{y}" width="{v*scale:.1f}" height="{bar_h}" rx="2" fill="{color}"/>')
        out.append(f'<text x="{left+v*scale+5:.1f}" y="{y+bar_h-3}" class="val">{v:.1f} ms</text>')
    out.append(f'<text x="{left}" y="{h-4}" class="ax">Limit (REQ-10): {LIMIT_MS:.0f} ms, far to the right of this scale. Grey: TC18, error answer with the bus unplugged (not timed).</text>')
    out.append("</svg>")
    return "".join(out)


def build_html(reqs: list[dict], runs: list[tuple[str, list[dict]]]) -> str:
    run_name, rows = runs[-1]
    by_id = {r["test_id"]: r for r in rows}
    passed = sum(r["result"] == "PASS" for r in rows)
    times = [float(r["response_ms"]) for r in rows if r["test_id"] != "TC18"]
    req_rows, req_pass = [], 0
    for req in reqs:
        status, ids = requirement_status(req, by_id)
        req_pass += status == "PASS"
        tcs = " ".join(f'<span class="tc {"ok" if by_id.get(t, {}).get("result") == "PASS" else "bad"}">{t}</span>' for t in ids)
        req_rows.append(f"<tr><td><b>{req['req_id']}</b></td><td>{html.escape(req['description'])}</td>"
                        f"<td>{html.escape(req['type'])}</td><td>{tcs}</td><td>{badge(status)}</td></tr>")

    tc_rows = "".join(
        f"<tr><td>{r['test_id']}</td><td>{html.escape(r['description'])}</td><td><code>{html.escape(r['command'])}</code></td>"
        f"<td><code>{html.escape(r['expected'])}</code></td><td><code>{html.escape(r['actual'])}</code></td>"
        f"<td>{r['response_ms']}</td><td>{badge(r['result'])}</td></tr>" for r in rows)

    hist_rows = "".join(
        f"<tr><td>{name}</td><td>{len(rs)}</td><td>{sum(x['result']=='PASS' for x in rs)}</td>"
        f"<td>{sum(x['result']!='PASS' for x in rs)}</td></tr>" for name, rs in reversed(runs))

    kpis = [("Test cases", f"{len(rows)}"), ("Passed", f"{passed} / {len(rows)}"),
            ("Requirements met", f"{req_pass} / {len(reqs)}"),
            ("Avg response", f"{sum(times)/len(times):.1f} ms"), ("Max response", f"{max(times):.1f} ms")]
    kpi_html = "".join(f'<div class="kpi"><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in kpis)

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Test report – CAN ECU test bench</title>
<style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:32px auto;max-width:980px;color:#1f2328;padding:0 16px}}
h1{{margin:0 0 4px;font-size:24px}} h2{{font-size:17px;margin:28px 0 8px;color:{BLUE}}}
.sub{{color:#59636e;margin-bottom:18px}}
.kpis{{display:flex;gap:12px;flex-wrap:wrap}} .kpi{{border:1px solid #d1d9e0;border-radius:8px;padding:10px 14px;min-width:140px}}
.kpi .k{{font-size:12px;color:#59636e}} .kpi .v{{font-size:22px;font-weight:600}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #e5e9ed;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f6f8fa}} td:first-child{{white-space:nowrap}} code{{font-size:12px}}
.badge{{color:#fff;border-radius:10px;padding:2px 8px;font-size:11px;font-weight:600}}
.tc{{display:inline-block;border-radius:4px;padding:0 5px;margin:1px;font-size:11px}} .tc.ok{{background:#dafbe1}} .tc.bad{{background:#ffebe9}}
svg .ax{{font-size:9px;fill:#59636e}} svg .val{{font-size:9px;fill:#1f2328}}
</style></head><body>
<h1>Test report – CAN ECU test bench</h1>
<div class="sub">Run {run_name} · generated {datetime.now():%Y-%m-%d %H:%M} by tools/make_report.py</div>
<div class="kpis">{kpi_html}</div>
<h2>Requirement coverage</h2>
<table><tr><th>ID</th><th>Requirement</th><th>Type</th><th>Verified by</th><th>Status</th></tr>{''.join(req_rows)}</table>
<h2>Response time per test case</h2>{response_chart(rows)}
<h2>Test cases (latest run)</h2>
<table><tr><th>ID</th><th>Description</th><th>Command</th><th>Expected</th><th>Actual</th><th>ms</th><th>Result</th></tr>{tc_rows}</table>
<h2>Run history</h2>
<table><tr><th>Run</th><th>Tests</th><th>Pass</th><th>Fail</th></tr>{hist_rows}</table>
</body></html>"""


def main() -> None:
    reqs, runs = load()
    out = ROOT / "docs" / "test_report.html"
    out.write_text(build_html(reqs, runs), encoding="utf-8")
    print(f"Report written: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
