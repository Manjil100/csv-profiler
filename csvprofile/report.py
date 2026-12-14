"""A standalone HTML report: one file, no JavaScript, charts drawn as inline SVG."""

import html
import os

STYLE = """
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
main{max-width:980px;margin:0 auto;padding:32px 20px}
h1{font-size:24px;margin:0 0 4px}
.meta{color:#5b6472;margin:0 0 24px}
.issues{background:#fff7e6;border:1px solid #f3d9a4;border-radius:10px;padding:14px 18px;margin-bottom:24px}
.issues h2{font-size:16px;margin:0 0 8px}
.issues li{margin:2px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:14px}
.card{background:#fff;border:1px solid #e2e5ea;border-radius:10px;padding:14px 16px}
.card h3{font-size:16px;margin:0;display:flex;justify-content:space-between;gap:8px}
.type{font-size:12px;font-weight:500;color:#3557c5;background:#e8eefc;border-radius:999px;padding:2px 8px}
dl{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;margin:10px 0 0;font-size:13px}
dt{color:#5b6472}dd{margin:0}
svg{display:block;margin-top:10px}
.warn{color:#9a5b00;font-size:13px;margin:8px 0 0;padding-left:18px}
"""


def bars_svg(histogram, width=258, height=56):
    if not histogram:
        return ""
    top = max(c for _, _, c in histogram) or 1
    w = width / len(histogram)
    rects = []
    for i, (low, high, count) in enumerate(histogram):
        h = count / top * (height - 4)
        rects.append(f'<rect x="{i * w + 1:.1f}" y="{height - h:.1f}" width="{w - 2:.1f}" height="{h:.1f}" '
                     f'rx="2" fill="#5b7cff"><title>{low:g} to {high:g}: {count}</title></rect>')
    return f'<svg width="{width}" height="{height}" role="img" aria-label="spread of values">{"".join(rects)}</svg>'


def top_svg(top, width=258):
    if not top:
        return ""
    most = top[0][1] or 1
    rows = []
    for i, (value, count) in enumerate(top):
        y = i * 20
        bar = (width - 110) * count / most
        rows.append(f'<text x="0" y="{y + 13}" font-size="12" fill="#1d2330">{html.escape(str(value))[:16]}</text>'
                    f'<rect x="110" y="{y + 3}" width="{bar:.1f}" height="12" rx="2" fill="#9fb3ff"/>'
                    f'<text x="{114 + bar:.1f}" y="{y + 13}" font-size="11" fill="#5b6472">{count}</text>')
    h = len(top) * 20
    return f'<svg width="{width + 30}" height="{h}" role="img" aria-label="most common values">{"".join(rows)}</svg>'


def column_card(col):
    e = html.escape
    facts = [("missing", f"{col.missing} ({col.missing_pct:.0f}%)"), ("unique", f"{col.unique:,}")]
    for key, value in (col.stats or {}).items():
        if key == "outliers":
            continue
        facts.append((key.replace("_", " "), f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else value))
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(str(v))}</dd>" for k, v in facts)
    chart = top_svg(col.top) if col.top else bars_svg(col.histogram)
    warns = "".join(f"<li>{e(w)}</li>" for w in col.warnings)
    warns = f'<ul class="warn">{warns}</ul>' if warns else ""
    return (f'<section class="card"><h3>{e(col.name)} <span class="type">{e(col.type)}</span></h3>'
            f"<dl>{dl}</dl>{chart}{warns}</section>")


def render_html(profile):
    e = html.escape
    name = os.path.basename(profile.path)
    issues = [f"{profile.duplicate_rows} row(s) appear more than once"] if profile.duplicate_rows else []
    issues += [f"<b>{e(c.name)}</b>: {e(w)}" for c in profile.columns for w in c.warnings]
    issue_box = (f'<div class="issues"><h2>Worth a look ({len(issues)})</h2><ul>'
                 + "".join(f"<li>{i}</li>" for i in issues) + "</ul></div>") if issues else ""
    cards = "".join(column_card(c) for c in profile.columns)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{e(name)} profile</title><style>{STYLE}</style></head><body><main>"
            f"<h1>{e(name)}</h1><p class=\"meta\">{profile.rows:,} rows · {len(profile.columns)} columns</p>"
            f'{issue_box}<div class="grid">{cards}</div></main></body></html>\n')


def write_html(profile, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_html(profile))
