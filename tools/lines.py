"""Weekly line graphs as inline SVG. No scripts: hovering a week shows its count through CSS.

Each figure carries a wide and a narrow drawing; brief.css shows whichever fits its container.
A category keeps its color (.lg-c-<id> in brief.css) on every graph; the five were checked to stay
distinct from each other on the dark panel, including for color-blind readers.
"""
import html

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def esc(text):
    return html.escape(str(text), quote=True)


def day(d):
    return f"{d.day} {MONTHS[d.month - 1]}"


def items(n):
    return f"{n} item" + ("" if n == 1 else "s")


def scale_top(values):
    """Highest gridline and the step between gridlines."""
    top = max(values, default=0) or 1
    step = next(s for s in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if top / s <= 5)
    return -(-top // step) * step, step


def _frame(weeks, scale, cls, w, h, size, head):
    """Opens the drawing with gridlines and month labels; returns it with the x and y scales."""
    left, right, foot = 34, 18, 30
    top, step = scale
    pw, ph = w - left - right, h - head - foot
    slot = pw / max(1, len(weeks) - 1)
    x = lambda i: left + slot * i
    y = lambda v: head + ph * (1 - v / top)
    o = [f'<svg class="{cls}" viewBox="0 0 {w} {h}" style="font-size:{size}px" aria-hidden="true" focusable="false">']
    for v in range(0, top + 1, step):
        o.append(f'<line class="lg-grid" x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                 f'<text class="lg-ax" x="{left - 9}" y="{y(v) + size * .35:.1f}" text-anchor="end">{v}</text>')
    firsts = [i for i, wk in enumerate(weeks) if i == 0 or wk.month != weeks[i - 1].month]
    for i, after in zip(firsts, firsts[1:] + [None]):
        if after is not None and x(after) - x(i) < size * 3.5:
            continue  # a month with only a week or so here would collide with the next label
        anchor = "end" if x(i) > w - right - size else "start" if i == 0 else "middle"
        o.append(f'<text class="lg-ax" x="{x(i):.1f}" y="{h - 9}" text-anchor="{anchor}">{MONTHS[weeks[i].month - 1]}</text>')
    return o, x, y, slot, left, right


def _svg(weeks, values, start, scale, cls, w, h, size):
    head = 46
    o, x, y, slot, left, right = _frame(weeks, scale, cls, w, h, size, head)
    if start:
        o.append(f'<text class="lg-ax" x="{left + 8}" y="{y(0) - 10:.1f}">Not tracked before {day(weeks[start])}</text>')
    pts = [(x(i), y(v)) for i, v in enumerate(values) if i >= start]
    o.append('<polyline class="lg-line" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>')
    end = len(values) - 1
    peak = max(range(start, len(values)), key=lambda i: (values[i], i))
    for i in sorted({peak, end}):
        anchor = "end" if x(i) > w - right - 12 else "middle"
        o.append(f'<circle class="lg-dot" cx="{x(i):.1f}" cy="{y(values[i]):.1f}" r="4"/>'
                 f'<text class="lg-val" x="{x(i):.1f}" y="{y(values[i]) - 10:.1f}" text-anchor="{anchor}">{values[i]}</text>')
    for i in range(start, len(values)):
        a = "start" if x(i) < w * .2 else "end" if x(i) > w * .8 else "middle"
        o.append(f'<g class="lg-wk"><rect x="{x(i) - slot / 2:.1f}" y="0" width="{slot:.1f}" height="{h}"/>'
                 f'<g><line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{head - 20}" y2="{y(0):.1f}"/>'
                 f'<circle class="lg-dot" cx="{x(i):.1f}" cy="{y(values[i]):.1f}" r="5"/>'
                 f'<text x="{x(i):.1f}" y="{size + 3}" text-anchor="{a}">Week of {day(weeks[i])}: {items(values[i])}</text></g></g>')
    o.append("</svg>")
    return "".join(o)


def _multi_svg(weeks, series, scale, cls, w, h, size):
    head = 18
    o, x, y, slot, left, right = _frame(weeks, scale, cls, w, h, size, head)
    # Whole numbers often tie, so each line is nudged a hair to keep a tied line from hiding the one under it.
    nudge = lambda k: (k - (len(series) - 1) / 2) * 1.5
    for k, (cid, _, values, start) in enumerate(series):
        o.append(f'<polyline class="lg-line lg-c-{cid}" points="' + " ".join(
            f"{x(i):.1f},{y(v) + nudge(k):.1f}" for i, v in enumerate(values) if i >= start) + '"/>')
        o.append(f'<circle class="lg-dot lg-c-{cid}" cx="{x(len(values) - 1):.1f}" cy="{y(values[-1]) + nudge(k):.1f}" r="4"/>')
    row = size * 1.55
    bw, bh = size * 21, row * (len(series) + 2) + 10
    for i, wk in enumerate(weeks):
        bx = x(i) + 12 if x(i) + 12 + bw <= w - 4 else x(i) - 12 - bw
        bx = min(max(bx, 2), w - bw - 2)
        by = head - 8
        o.append(f'<g class="lg-wk"><rect x="{x(i) - slot / 2:.1f}" y="0" width="{slot:.1f}" height="{h}"/><g>'
                 f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{head}" y2="{y(0):.1f}"/>')
        for k, (cid, _, values, start) in enumerate(series):
            if i >= start:
                o.append(f'<circle class="lg-dot lg-c-{cid}" cx="{x(i):.1f}" cy="{y(values[i]) + nudge(k):.1f}" r="5"/>')
        o.append(f'<rect class="lg-box" x="{bx:.1f}" y="{by}" width="{bw:.1f}" height="{bh:.1f}" rx="4"/>'
                 f'<text x="{bx + 12:.1f}" y="{by + row:.1f}">Week of {day(wk)}</text>')
        lines = [(cid, name, str(values[i]) if i >= start else "not tracked") for cid, name, values, start in series]
        lines.append(("", "All categories", str(sum(s[2][i] for s in series))))
        for r, (cid, name, shown) in enumerate(lines, 2):
            ty = by + row * r
            if cid:
                o.append(f'<line class="lg-key lg-c-{cid}" x1="{bx + 12:.1f}" x2="{bx + 26:.1f}" y1="{ty - size * .35:.1f}" y2="{ty - size * .35:.1f}"/>')
            o.append(f'<text class="lg-n" x="{bx + 34:.1f}" y="{ty:.1f}">{esc(name)}</text>'
                     f'<text class="lg-v" x="{bx + bw - 12:.1f}" y="{ty:.1f}" text-anchor="end">{shown}</text>')
        o.append("</g></g>")
    o.append("</svg>")
    return "".join(o)


def multi_graph(weeks, series):
    """series: list of (id, name, values, start), drawn as one colored line each with a legend above."""
    scale = scale_top([v for _, _, values, _ in series for v in values])
    legend = "".join(f'<span><i class="lg-c-{cid}"></i>{esc(name)}</span>' for cid, name, _, _ in series)
    return (f'<div class="lg-legend">{legend}</div><div class="lg-fig">' + _multi_svg(weeks, series, scale, "lg-wide", 920, 340, 13)
            + _multi_svg(weeks, series, scale, "lg-narrow", 360, 280, 12) + "</div>")


def line_graph(weeks, values, start=0, scale=None, cid="total"):
    """start: index of the first week with data; earlier weeks are left blank instead of drawn as zero."""
    scale = scale or scale_top(values)
    return (f'<div class="lg-fig lg-c-{cid}">' + _svg(weeks, values, start, scale, "lg-wide", 920, 270, 13)
            + _svg(weeks, values, start, scale, "lg-narrow", 360, 230, 12) + "</div>")
