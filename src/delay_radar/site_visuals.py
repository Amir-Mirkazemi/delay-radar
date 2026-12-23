"""The picture parts of the page: the hub map. Plain inline SVG and CSS, no scripts, no images.

Colors come from the same theme variables as the rest of the page, so the light and dark schemes
and the contrast tests cover them too."""
from html import escape

from delay_radar import us_map

CSS = """
@keyframes spin{to{transform:rotate(360deg)}}
.reacts{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:12px 0}
.reacts figure{margin:0;padding:12px 12px 10px;background:var(--panel);border:1px solid var(--line);border-radius:14px}
.reacts figcaption{font-size:.85rem;color:var(--muted);display:flex;flex-direction:column}
.reacts figcaption b{color:var(--text)}
.reacts svg{width:100%;height:auto;display:block;margin-bottom:6px}
.reacts .area{fill:color-mix(in srgb,var(--accent) 18%,transparent)}
.reacts .line{fill:none;stroke:var(--accent);stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
.reacts .base{stroke:var(--line);stroke-width:1}
.reacts .end{fill:var(--accent)}
.radar{position:relative;width:min(100%,340px);aspect-ratio:1;margin:0 auto}
.radar svg{position:absolute;inset:0;width:100%;height:100%}
.radar .sweep{position:absolute;inset:3.3%;border-radius:50%;animation:spin 8s linear infinite;
background:conic-gradient(from 0deg,transparent 0 280deg,color-mix(in srgb,var(--accent) 42%,transparent) 359deg,var(--accent) 360deg);
-webkit-mask:radial-gradient(circle,black 0 99%,transparent 100%);mask:radial-gradient(circle,black 0 99%,transparent 100%)}
.radar .disc{fill:var(--panel);stroke:var(--line);stroke-width:1.5}
.radar .ring{fill:none;stroke:var(--line);stroke-width:1;stroke-dasharray:3 5}
.radar .cross{stroke:var(--line);stroke-width:1}
.radar .tick{fill:var(--muted);font:10px ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.radar .blip circle{stroke:var(--bg);stroke-width:2}
.radar .blip.Low circle{fill:var(--low)}.radar .blip.Moderate circle{fill:var(--mid)}.radar .blip.High circle{fill:var(--high)}
.radar .blip text{fill:var(--text);font:700 11px ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.radar .core{position:absolute;inset:0;display:grid;place-content:center;text-align:center;pointer-events:none}
.radar .core b{font:700 2.2rem/1 ui-monospace,"SF Mono",Menlo,Consolas,monospace;
background:var(--panel);border-radius:10px;padding:4px 10px}
.radar .core span{color:var(--muted);font-size:.72rem;margin-top:4px}
.radar.Low .core b{color:var(--low)}.radar.Moderate .core b{color:var(--mid)}.radar.High .core b{color:var(--high)}
.radar-cap{color:var(--muted);font-size:.82rem;text-align:center;margin:8px auto 0;max-width:34ch}
@keyframes blipin{from{opacity:0;transform:scale(.2)}to{opacity:1;transform:none}}
.radar .blip{transform-box:fill-box;transform-origin:center;animation:blipin .6s cubic-bezier(.2,1.4,.4,1) both}
.radar .blip:nth-of-type(2){animation-delay:.12s}.radar .blip:nth-of-type(3){animation-delay:.24s}
.radar .blip:nth-of-type(4){animation-delay:.36s}.radar .blip:nth-of-type(5){animation-delay:.48s}
@media (prefers-reduced-motion:reduce){.radar .sweep{animation:none;display:none}.radar .blip{animation:none}}
@media print{.radar .sweep{display:none}}
.map{margin:28px 0 0;padding:22px 18px 14px;border:1px solid var(--line);border-radius:16px;background-color:var(--panel);background-image:linear-gradient(color-mix(in srgb,var(--line) 45%,transparent) 1px,transparent 1px),linear-gradient(90deg,color-mix(in srgb,var(--line) 45%,transparent) 1px,transparent 1px);background-size:36px 36px;background-position:-1px -1px}
.map svg{display:block;width:100%;max-width:560px;height:auto;margin:0 auto}
.map .land{fill:var(--raised);stroke:var(--muted);stroke-opacity:.45;stroke-width:1.5;stroke-linejoin:round}
.map .pin circle.dot{stroke:var(--bg);stroke-width:2}
.map .pin.Low .dot{fill:var(--low)}.map .pin.Moderate .dot{fill:var(--mid)}.map .pin.High .dot{fill:var(--high)}
.map .pin .mark{fill:var(--bg)}
.map .pin .ring{fill:none;stroke-width:2;opacity:0}
.map .pin.Low .ring{stroke:var(--low)}.map .pin.Moderate .ring{stroke:var(--mid)}.map .pin.High .ring{stroke:var(--high)}
@keyframes ping{0%{transform:scale(1);opacity:.75}100%{transform:scale(2.6);opacity:0}}
.map .pin .ring{transform-box:fill-box;transform-origin:center}
.map .pin.High .ring{animation:ping 1.8s ease-out infinite}
.map .pin.Moderate .ring{animation:ping 3.4s ease-out infinite}
@media (prefers-reduced-motion:reduce){.map .pin.High .ring,.map .pin.Moderate .ring{animation:none}}
@media print{.map .pin.High .ring,.map .pin.Moderate .ring{animation:none}}
.map .code{fill:var(--text);font:700 14px ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.map .pct{fill:var(--muted);font:13px system-ui,sans-serif}
@media (max-width:560px){.map .code{font-size:23px}.map .pct{font-size:21px}}
.map a:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}
.map figcaption{color:var(--muted);font-size:.85rem;text-align:center;margin-top:8px;background:var(--panel);border-radius:8px;padding:4px 10px}
"""


def pin_mark(level: str, x: float, y: float) -> str:
    """A small shape inside the pin so the level shows without color: nothing for Low, a bar for
    Moderate, an exclamation mark for High."""
    if level == "Moderate":
        return f'<rect class="mark" x="{x - 4}" y="{y - 1.25}" width="8" height="2.5" rx="1"/>'
    if level == "High":
        return (f'<rect class="mark" x="{x - 1.25}" y="{y - 5}" width="2.5" height="6.5" rx="1"/>'
                f'<circle class="mark" cx="{x}" cy="{y + 4}" r="1.5"/>')
    return ""


def hub_map(hubs: list[dict] | None, linked: bool = False) -> str:
    """The lower 48 with one pin per hub, colored by that hub's worst reading. Left out with no hubs.
    With `linked`, each pin is a link to hubs/<HUB>.html."""
    if not hubs:
        return ""
    pins, said = "", []
    for h in hubs:
        x, y = us_map.project(h["lat"], h["lon"])
        lv, pct = escape(h["level"]), int(h["pct"])
        text = f'{h["city"]} ({h["hub"]}): worst reading {pct}%, {h["level"]}'
        said.append(f'{h["city"]} {pct}% {h["level"]}')
        pins += ((f'<a href="hubs/{escape(h["hub"])}.html">' if linked else "") +
                 f'<g class="pin {lv}"><title>{escape(text)}</title>'
                 f'<circle class="ring" cx="{x}" cy="{y}" r="9"/><circle class="dot" cx="{x}" cy="{y}" r="8"/>'
                 f'{pin_mark(h["level"], x, y)}'
                 f'<text class="lbl" x="{x + 14}" y="{y + 5}"><tspan class="code">{escape(h["hub"])}</tspan>'
                 f'<tspan class="pct" dx="6">{pct}%</tspan></text></g>' + ("</a>" if linked else ""))
    label = "Map of the hubs, worst reading at each: " + "; ".join(said)
    role = "group" if linked else "img"          # an image hides its children, and a link must stay reachable
    return (f'<figure class="map"><svg viewBox="0 0 {us_map.WIDTH} {us_map.HEIGHT}" role="{role}" '
            f'aria-label="{escape(label)}"><path class="land" d="{us_map.outline_path()}"/>{pins}</svg>'
            f'<figcaption>Each pin shows the worst departure or arrival reading at that hub right now. A bar inside a pin means Moderate; an exclamation mark means High.</figcaption>'
            f'</figure>')


RADAR_MID, RADAR_R0, RADAR_SPAN, RADAR_MAX = 160, 36, 114, 60      # centre, inner gap, usable radius, pct at the edge


def radar_radius(pct: float) -> float:
    """Distance from the centre for a risk: 0% sits just outside the number, 60% and above on the rim."""
    return RADAR_R0 + RADAR_SPAN * min(max(pct, 0), RADAR_MAX) / RADAR_MAX


def radar(hubs: list[dict] | None, network: dict | None, low_below: int = 15, high_from: int = 30) -> str:
    """A polar chart of the hubs: one dot per hub, farther from the centre means a higher worst
    reading, with rings at the band edges. A slow sweep turns over it. The network average sits in
    the middle. Left out with no hubs."""
    if not hubs:
        return ""
    import math
    rings = "".join(f'<circle class="ring" cx="{RADAR_MID}" cy="{RADAR_MID}" r="{radar_radius(v):.1f}"/>'
                    f'<text class="tick" x="{RADAR_MID + 3}" y="{RADAR_MID + radar_radius(v) - 4:.1f}">{label}</text>'
                    for v, label in ((low_below, f"{low_below}%"), (high_from, f"{high_from}%"), (RADAR_MAX, f"{RADAR_MAX}%+")))
    blips, said = "", []
    for i, h in enumerate(sorted(hubs, key=lambda h: h["hub"])):
        angle = math.radians(-90 + 360 * i / len(hubs) + 18)
        r, pct = radar_radius(h["pct"]), int(h["pct"])
        x, y = RADAR_MID + r * math.cos(angle), RADAR_MID + r * math.sin(angle)
        dx = 12 if math.cos(angle) >= 0 else -12
        anchor = "start" if dx > 0 else "end"
        said.append(f'{h["hub"]} {pct}% {h["level"]}')
        blips += (f'<g class="blip {escape(h["level"])}"><title>{escape(h["hub"])}: worst reading {pct}% ({escape(h["level"])})</title><circle cx="{x:.1f}" cy="{y:.1f}" r="7"/>'
                  f'<text x="{x + dx:.1f}" y="{y + 4:.1f}" text-anchor="{anchor}">{escape(h["hub"])}</text></g>')
    n = network or {}
    level = n.get("level")
    cls = f"radar {level}" if level in ("Low", "Moderate", "High") else "radar"
    core = (f'<div class="core"><b>{int(n["average_pct"])}%</b><span>network average</span></div>'
            if n.get("average_pct") is not None else "")
    label = ("Radar chart of the worst reading at each hub, farther from the centre is higher: "
             + "; ".join(said))
    return (f'<figure class="{cls}" role="img" aria-label="{escape(label)}">'
            '<div class="sweep" aria-hidden="true"></div>'
            f'<svg viewBox="0 0 320 320" focusable="false"><circle class="disc" cx="{RADAR_MID}" cy="{RADAR_MID}" r="{RADAR_R0 + RADAR_SPAN + 6}"/>'
            f'<line class="cross" x1="{RADAR_MID}" y1="20" x2="{RADAR_MID}" y2="300"/>'
            f'<line class="cross" x1="20" y1="{RADAR_MID}" x2="300" y2="{RADAR_MID}"/>{rings}{blips}</svg>{core}</figure>')




REACT_W, REACT_H, REACT_PAD = 200, 90, 8


def _fmt(x: float) -> str:
    return f"{x:g}"


def reacts(curves: list[dict] | None) -> str:
    """Small charts, one per weather input, drawn on one shared 0-to-top scale so a steep curve really
    is a bigger effect than a flat one. Each says in words where it starts and ends. Left out when empty."""
    curves = [c for c in curves or [] if len(c.get("points", [])) >= 2]
    if not curves:
        return ""
    top = max(10.0, -(-max(p["pct"] for c in curves for p in c["points"]) // 10) * 10)
    inner_w, inner_h = REACT_W - 2 * REACT_PAD, REACT_H - 2 * REACT_PAD
    figs = ""
    for c in curves:
        pts = c["points"]
        xy = [(REACT_PAD + inner_w * i / (len(pts) - 1), REACT_PAD + inner_h * (1 - p["pct"] / top))
              for i, p in enumerate(pts)]
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
        base = REACT_PAD + inner_h
        first, last = pts[0], pts[-1]
        unit = escape(c["unit"])
        words = (f'{c["label"]} from {_fmt(first["x"])} to {_fmt(last["x"])} {c["unit"]}: the model\'s '
                 f'average risk goes from {first["pct"]:g}% to {last["pct"]:g}%')
        figs += (f'<figure role="img" aria-label="{escape(words)}">'
                 f'<svg viewBox="0 0 {REACT_W} {REACT_H}" focusable="false">'
                 f'<line class="base" x1="{REACT_PAD}" y1="{base}" x2="{REACT_W - REACT_PAD}" y2="{base}"/>'
                 f'<polygon class="area" points="{REACT_PAD},{base} {path} {REACT_W - REACT_PAD},{base}"/>'
                 f'<polyline class="line" points="{path}"/>'
                 f'<circle class="end" cx="{xy[-1][0]:.1f}" cy="{xy[-1][1]:.1f}" r="3.5"/></svg>'
                 f'<figcaption><b>{escape(c["label"])}</b><span>{_fmt(first["x"])} to {_fmt(last["x"])} {unit}</span></figcaption>'
                 f'<figcaption><span>{first["pct"]:g}% at {_fmt(first["x"])}</span>'
                 f'<span>{last["pct"]:g}% at {_fmt(last["x"])}</span></figcaption></figure>')
    return f'<div class="reacts">{figs}</div>'
