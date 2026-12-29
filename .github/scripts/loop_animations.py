#!/usr/bin/env python3
import math
import re
import sys
from pathlib import Path

GROW_SECONDS = 3
HOLD_SECONDS = 2
DURATION = GROW_SECONDS + HOLD_SECONDS
GROW_FRACTION = GROW_SECONDS / DURATION
PIE_STEP_DEGREES = 1
TARGETS = ("height", "points")
# Why: github-profile-3d-contrib paints language slices with GitHub's own language colors (TypeScript #3178c6, Python #3572A5); remapped to the Solarized palette in .github/profile-3d-settings.json so the chart matches the rest of the SVG
COLOR_OVERRIDES = {"#3178c6": "#268bd2", "#3572A5": "#2aa198"}
PATTERN = re.compile(rf'<(animate|animateTransform)\s([^>]*?)values="([^"]+)"([^>]*?)dur="{GROW_SECONDS}s"\s+repeatCount="1"')
FADE = re.compile(r'<animate attributeName="fill-opacity"[^>]*>\s*</animate>')
PIE = re.compile(
    r'<path d="M([-\d.]+),([-\d.]+)A([\d.]+),[\d.]+,0,\d,1,([-\d.]+),([-\d.]+)'
    r'L[-\d.]+,[-\d.]+A([\d.]+),[\d.]+,0,\d,0,[-\d.]+,[-\d.]+Z"([^>]*)>'
    r'(<title>[^<]*</title>)?</path>'
)


def fmt(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def polar(radius: float, angle: float) -> tuple[float, float]:
    rad = math.radians(angle)
    return radius * math.sin(rad), -radius * math.cos(rad)


def wedge(r_out: float, r_in: float, start: float, end: float) -> str:
    xo0, yo0 = polar(r_out, start)
    xo1, yo1 = polar(r_out, end)
    xi0, yi0 = polar(r_in, start)
    xi1, yi1 = polar(r_in, end)
    return (
        f"M{fmt(xo0)},{fmt(yo0)}A{fmt(r_out)},{fmt(r_out)},0,0,1,{fmt(xo1)},{fmt(yo1)}"
        f"L{fmt(xi1)},{fmt(yi1)}A{fmt(r_in)},{fmt(r_in)},0,0,0,{fmt(xi0)},{fmt(yi0)}Z"
    )


def clockwise(x: float, y: float) -> float:
    return math.degrees(math.atan2(x, -y)) % 360


def loop(m: re.Match) -> str:
    kind, before, values, after = m.groups()
    if kind == "animate" and not any(f'attributeName="{name}"' in before for name in TARGETS):
        return m.group(0)
    steps = values.split(";")
    key_times = [f"{i * GROW_FRACTION / (len(steps) - 1):g}" for i in range(len(steps))] + ["1"]
    parts = [
        f"<{kind}",
        before.strip(),
        f'values="{values};{steps[-1]}"',
        after.strip(),
        f'keyTimes="{";".join(key_times)}"',
        f'dur="{DURATION}s"',
        'repeatCount="indefinite"',
    ]
    return " ".join(part for part in parts if part)


def pie(m: re.Match) -> str:
    x0, y0, r_out, x1, y1, r_in, attrs, title = m.groups()
    title = title or ""
    r_out, r_in = float(r_out), float(r_in)
    start = clockwise(float(x0), float(y0))
    span = (clockwise(float(x1), float(y1)) - start) % 360 or 360
    split = span > 180
    cuts = [start, start + 180, start + span] if split else [start, start + span]
    if split:
        attrs = attrs.replace('style="', 'style="stroke: none; ', 1)
    paths = []
    for from_angle, to_angle in zip(cuts, cuts[1:]):
        t_end = to_angle / 360 * GROW_FRACTION
        zero = wedge(r_out, r_in, from_angle, from_angle)
        full = wedge(r_out, r_in, from_angle, to_angle)
        frames = [] if from_angle == 0 else [(0.0, zero)]
        angle = from_angle
        while angle < to_angle:
            frames.append((angle / 360 * GROW_FRACTION, wedge(r_out, r_in, from_angle, angle)))
            angle += PIE_STEP_DEGREES
        frames += [(t_end, full), (1.0, full)]
        values = ";".join(shape for _, shape in frames)
        times = ";".join(f"{t:g}" for t, _ in frames)
        paths.append(
            f'<path d="{zero}"{attrs}>{title}'
            f'<animate attributeName="d" values="{values}" keyTimes="{times}" dur="{DURATION}s" repeatCount="indefinite"></animate>'
            "</path>"
        )
    return "".join(paths)


def main() -> None:
    svg_path = Path(sys.argv[1])
    svg = svg_path.read_text(encoding="utf-8")
    svg, fades = FADE.subn("", svg)
    svg, looped = PATTERN.subn(loop, svg)
    svg, pies = PIE.subn(pie, svg)
    assert fades and looped and pies, "unexpected svg structure"
    for old, new in COLOR_OVERRIDES.items():
        svg = svg.replace(old, new)
    svg_path.write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
