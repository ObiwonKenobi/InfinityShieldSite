#!/usr/bin/env python3
"""
"At a glance" overview for the rolling brief: a radial summary drawn as inline SVG,
built only from figures the brief already computes. No script; every node links to
its section, and the same figures are written out as a list for screen readers and
narrow screens (the SVG is hidden from assistive technology).
"""
import html
import math

import charts


def esc(t):
    return html.escape(str(t), quote=True)


def clip(t, n=36):
    t = str(t)
    return t if len(t) <= n else t[: n - 1].rstrip(" ,;:·") + "…"


def _short(name):
    return name.split(" · ")[0].split(" (")[0]


def nodes(d, s):
    """(section id, label, value, sub, flag) in clockwise order from the top."""
    v, ch, k, sp = d["vulns"], d.get("changes"), s.get("kev"), s.get("speed")
    out = []
    if ch:
        out.append(("new", "New this week", f'{len(ch["added"])} added', f'{len(ch["updated"])} updated since {ch["since"]}', False))
    out.append(("vulns", "Exploited vulnerabilities", f'{s["exploited_rows"]} of {s["vuln_rows"]}', clip("top: " + _short(v[0]["product"])) if v else "", False))
    if k:
        out.append(("kev", "CISA KEV", f'{k["in_window_count"]} added', f'{len(k["due_soon"])} federal due dates in 14 days', False))
    if sp and sp.get("window"):
        w = sp["window"]
        days = f'{w["median"]:g} day' + ("" if w["median"] == 1 else "s")
        out.append(("speed", "Exploitation speed", days, f'median to KEV · {w["within7"] * 100:.0f}% within a week', False))
    out.append(("supply", "Supply chain", f'{len(d["supply"])} incident' + ("s" if len(d["supply"]) != 1 else ""), clip(d["supply"][0]["label"]) if d["supply"] else "", False))
    out.append(("breaches", "Data breaches", charts.compact(s["records"]), f'people or records · {s["breaches"]} breaches, {s["disclosed"]} counted', False))
    out.append(("other", "Law enforcement, research", f'{len(d["other"])} items', clip(d["other"][0]["label"]) if d["other"] else "", False))
    if d.get("outages"):
        out.append(("outages", "Outages, no attack", f'{len(d["outages"])}', clip(d["outages"][0]["label"]), False))
    unv = d.get("unverified")
    if isinstance(unv, list) and unv:
        out.append(("unverified", "Unverified claims", f'{len(unv)} held back', "single source or claim only", False))
    out.append(("do", "What to do", f'{len(d["todo"])} actions', clip(d["todo"][0], 40), True))
    return out


RING = [("vulns", "Vulnerabilities"), ("supply", "Supply"), ("breaches", "Breaches"), ("other", "Research"), ("outages", "Outages")]


def _pt(cx, cy, r, deg):
    a = math.radians(deg - 90)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def _arc(cx, cy, r, a0, a1):
    x0, y0 = _pt(cx, cy, r, a0)
    x1, y1 = _pt(cx, cy, r, a1)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{x0:.1f},{y0:.1f} A{r},{r} 0 {large} 1 {x1:.1f},{y1:.1f}"


def render(d, s, window):
    ns = nodes(d, s)
    W, H, cx, cy = 1000, 620, 500, 310
    r_core, r_ring, r_node = 104, 136, 214
    svg = [f'<svg class="ov-svg" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">']
    # category ring, arcs sized by item counts
    counts = [(sid, name, len(d.get(sid, []))) for sid, name in RING if d.get(sid)]
    total = sum(c for _, _, c in counts) or 1
    gap, a = 3.0, 0.0
    usable = 360 - gap * len(counts)
    for i, (sid, name, c) in enumerate(counts):
        span = usable * c / total
        a0, a1 = a + gap / 2, a + gap / 2 + span
        svg.append(f'<path class="ov-seg" d="{_arc(cx, cy, r_ring, a0, a1)}"/>')
        if span >= 26:
            pid = f"ovp{i}"
            mid = (a0 + a1) / 2 % 360
            if 90 < mid < 270:  # bottom half: run the label path the other way so the text reads upright
                x1, y1 = _pt(cx, cy, r_ring + 24, a1)
                x0, y0 = _pt(cx, cy, r_ring + 24, a0)
                large = 1 if span > 180 else 0
                lp = f"M{x1:.1f},{y1:.1f} A{r_ring + 24},{r_ring + 24} 0 {large} 0 {x0:.1f},{y0:.1f}"
            else:
                lp = _arc(cx, cy, r_ring + 16, a0, a1)
            svg.append(f'<path id="{pid}" d="{lp}" fill="none" stroke="none"/>')
            svg.append(f'<text class="ov-seglabel"><textPath href="#{pid}" startOffset="50%" text-anchor="middle">{esc(name.upper())} {c}</textPath></text>')
        a += span + gap
    svg.append(f'<circle class="ov-inner" cx="{cx}" cy="{cy}" r="{r_ring - 14}"/>')
    svg.append(f'<circle class="ov-core" cx="{cx}" cy="{cy}" r="{r_core}"/>')
    issued = d["issued"]
    dated = sum(len(d.get(c, [])) for c in ("vulns", "supply", "breaches", "other", "outages"))
    svg += [
        f'<text class="ov-k" x="{cx}" y="{cy - 34}" text-anchor="middle">ROLLING 30 DAYS</text>',
        f'<text class="ov-c" x="{cx}" y="{cy}" text-anchor="middle">{esc(d["period"])}</text>',
        f'<text class="ov-s" x="{cx}" y="{cy + 26}" text-anchor="middle">{dated} dated items</text>',
        f'<text class="ov-s" x="{cx}" y="{cy + 44}" text-anchor="middle">issued {esc(issued)}</text>',
    ]
    # spokes and nodes
    n = len(ns)
    for i, (sid, label, value, sub, flag) in enumerate(ns):
        deg = i * 360 / n
        x0, y0 = _pt(cx, cy, r_ring + 4, deg)
        x1, y1 = _pt(cx, cy, r_node, deg)
        right = math.sin(math.radians(deg)) > 0.05
        left = math.sin(math.radians(deg)) < -0.05
        anchor = "start" if right else ("end" if left else "middle")
        dx = 14 if right else (-14 if left else 0)
        top = math.cos(math.radians(deg)) > 0.95
        bottom = math.cos(math.radians(deg)) < -0.95
        ty = y1 - 58 if top else (y1 + 26 if bottom else y1 - 12)
        cls = "ov-node flag" if flag else "ov-node"
        svg.append(f'<a href="#{sid}" class="{cls}">')
        svg.append(f'<line class="ov-spoke" x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}"/>')
        svg.append(f'<circle class="ov-dot" cx="{x1:.1f}" cy="{y1:.1f}" r="6"/>')
        tx = x1 + dx
        svg.append(f'<text class="ov-k" x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}">{esc(label.upper())}</text>')
        svg.append(f'<text class="ov-v" x="{tx:.1f}" y="{ty + 20:.1f}" text-anchor="{anchor}">{esc(value)}</text>')
        if sub:
            svg.append(f'<text class="ov-s" x="{tx:.1f}" y="{ty + 37:.1f}" text-anchor="{anchor}">{esc(sub)}</text>')
        svg.append('</a>')
    svg.append('</svg>')
    items = "".join(
        f'<li><a href="#{sid}"><span class="label">{esc(label)}</span> <b>{esc(value)}</b>' + (f' <span class="ov-li-s">{esc(sub)}</span>' if sub else "") + '</a></li>'
        for sid, label, value, sub, _f in ns
    )
    return "\n".join([
        '  <section aria-labelledby="overview" class="ov">',
        '    <h2 id="overview">At a glance</h2>',
        "    " + "".join(svg),
        f'    <ul class="ov-list">{items}</ul>',
        '  </section>',
    ])
