"""Weekly line graphs as inline SVG. No scripts: hovering a week shows its count through CSS.

Each figure carries a wide and a narrow drawing; brief.css shows whichever fits its container.
One hue on purpose: every graph has a single series, so color never has to carry meaning.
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


def _svg(weeks, values, start, scale, cls, w, h, size):
    left, right, head, foot = 34, 18, 46, 30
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


def line_graph(weeks, values, start=0, scale=None):
    """start: index of the first week with data; earlier weeks are left blank instead of drawn as zero."""
    scale = scale or scale_top(values)
    return ('<div class="lg-fig">' + _svg(weeks, values, start, scale, "lg-wide", 920, 270, 13)
            + _svg(weeks, values, start, scale, "lg-narrow", 360, 230, 12) + "</div>")
