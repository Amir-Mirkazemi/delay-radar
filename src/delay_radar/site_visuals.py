"""The picture parts of the page: the hub map. Plain inline SVG and CSS, no scripts, no images.

Colors come from the same theme variables as the rest of the page, so the light and dark schemes
and the contrast tests cover them too."""
from html import escape

from delay_radar import us_map

CSS = """
.map{margin:22px 0 0}
.map svg{display:block;width:100%;max-width:640px;height:auto;margin:0 auto}
.map .land{fill:var(--panel);stroke:var(--muted);stroke-opacity:.45;stroke-width:1.5;stroke-linejoin:round}
.map .pin circle.dot{stroke:var(--bg);stroke-width:2}
.map .pin.Low .dot{fill:var(--low)}.map .pin.Moderate .dot{fill:var(--mid)}.map .pin.High .dot{fill:var(--high)}
.map .pin .ring{fill:none;stroke-width:2;opacity:0}
.map .pin.Low .ring{stroke:var(--low)}.map .pin.Moderate .ring{stroke:var(--mid)}.map .pin.High .ring{stroke:var(--high)}
@keyframes ping{0%{transform:scale(1);opacity:.75}100%{transform:scale(2.6);opacity:0}}
.map .pin .ring{transform-box:fill-box;transform-origin:center}
.map .pin.High .ring{animation:ping 1.8s ease-out infinite}
.map .pin.Moderate .ring{animation:ping 3.4s ease-out infinite}
@media (prefers-reduced-motion:reduce){.map .pin .ring{animation:none}}
@media print{.map .pin .ring{animation:none}}
.map .code{fill:var(--text);font:700 14px ui-monospace,"SF Mono",Menlo,Consolas,monospace}
.map .pct{fill:var(--muted);font:13px system-ui,sans-serif}
.map figcaption{color:var(--muted);font-size:.85rem;text-align:center;margin-top:4px}
"""


def hub_map(hubs: list[dict] | None) -> str:
    """The lower 48 with one pin per hub, colored by that hub's worst reading. Left out with no hubs."""
    if not hubs:
        return ""
    pins, said = "", []
    for h in hubs:
        x, y = us_map.project(h["lat"], h["lon"])
        lv, pct = escape(h["level"]), int(h["pct"])
        text = f'{h["city"]} ({h["hub"]}): worst reading {pct}%, {h["level"]}'
        said.append(f'{h["city"]} {pct}% {h["level"]}')
        pins += (f'<g class="pin {lv}"><title>{escape(text)}</title>'
                 f'<circle class="ring" cx="{x}" cy="{y}" r="9"/><circle class="dot" cx="{x}" cy="{y}" r="8"/>'
                 f'<text class="code" x="{x + 14}" y="{y - 1}">{escape(h["hub"])}</text>'
                 f'<text class="pct" x="{x + 14}" y="{y + 14}">{pct}%</text></g>')
    label = "Map of the hubs, worst reading at each: " + "; ".join(said)
    return (f'<figure class="map"><svg viewBox="0 0 {us_map.WIDTH} {us_map.HEIGHT}" role="img" '
            f'aria-label="{escape(label)}"><path class="land" d="{us_map.outline_path()}"/>{pins}</svg>'
            f'<figcaption>Each pin shows the worst departure or arrival reading at that hub right now.</figcaption>'
            f'</figure>')
