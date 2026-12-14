"""The picture parts of the page: the hub map. Plain inline SVG and CSS, no scripts, no images.

Colors come from the same theme variables as the rest of the page, so the light and dark schemes
and the contrast tests cover them too."""
from html import escape

from delay_radar import us_map

CSS = """
.hero{margin:20px 0 0;border:1px solid var(--line);border-radius:6px;background:var(--panel);overflow:hidden}
.hero svg{display:block;width:100%;height:auto}
.hero .ground{stroke:var(--line);stroke-width:2}
.hero .runway{fill:var(--line)}
.hero .centerline{stroke:var(--muted);stroke-width:1.5;stroke-dasharray:10 8}
.hero .glide{fill:none;stroke:var(--muted);stroke-width:1.2;stroke-dasharray:2 7;stroke-linecap:round;opacity:.7}
.hero .lights circle{fill:var(--mid);opacity:.25}
.hero .body{fill:var(--text)}.hero .wing{fill:var(--muted)}.hero .win{fill:var(--panel)}
.hero .wheel{fill:var(--text)}
@keyframes land{
0%{transform:translate(-50px,48px) rotate(6deg);opacity:0}
8%{opacity:1}
62%{transform:translate(290px,111px) rotate(5deg)}
66%{transform:translate(312px,115px) rotate(0deg)}
90%{transform:translate(496px,115px) rotate(0deg);opacity:1}
100%{transform:translate(540px,115px) rotate(0deg);opacity:0}}
@keyframes strobe{0%,70%{opacity:.25}80%{opacity:1}100%{opacity:.25}}
.hero .plane{animation:land 11s ease-in-out infinite}
.hero .lights circle{animation:strobe 1.6s linear infinite}
@media (prefers-reduced-motion:reduce){
.hero .plane{animation:none;transform:translate(300px,115px)}
.hero .lights circle{animation:none}}
@media print{.hero{display:none}}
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


# A side-on airliner facing right, about 75 units long, drawn around its own middle. Original art.
PLANE = (
    '<g class="plane"><g class="gear"><path d="M-4 6V11M20 6V11" stroke="currentColor" stroke-width="2"/>'
    '<circle class="wheel" cx="-4" cy="12" r="2.6"/><circle class="wheel" cx="20" cy="12" r="2.6"/></g>'
    '<path class="wing" d="M-4 2L-18 17L-6 17L16 2Z"/>'
    '<path class="body" d="M-34 0C-34-6-24-8-8-8H22C33-8 40-3 40 0C40 3 33 6 22 6H-28C-32 6-34 4-34 0Z"/>'
    '<path class="body" d="M-34-2L-40-19H-29L-14-8Z"/>'
    '<ellipse class="wing" cx="7" cy="9" rx="8" ry="3.2"/>'
    + "".join(f'<circle class="win" cx="{x}" cy="-3" r="1.6"/>' for x in range(-16, 29, 7)) +
    '<path class="win" d="M31-6C35-5 38-3 38-1H30Z"/></g>')


def hero() -> str:
    """A decorative banner: a plane glides down the approach, lands, rolls out and fades, on a loop.
    It carries no information (the numbers are all in text), so it is hidden from screen readers."""
    lights = "".join(f'<circle cx="{x}" cy="137" r="2.2" style="animation-delay:{i * 0.2:.1f}s"/>'
                     for i, x in enumerate(range(250, 520, 30)))
    return ('<figure class="hero" aria-hidden="true"><svg viewBox="0 0 520 150" focusable="false">'
            '<path class="glide" d="M10 40C120 62 220 96 300 118"/>'
            '<line class="ground" x1="0" y1="132" x2="520" y2="132"/>'
            '<rect class="runway" x="230" y="125" width="290" height="14"/>'
            '<line class="centerline" x1="240" y1="132" x2="515" y2="132"/>'
            f'<g class="lights">{lights}</g>{PLANE}</svg></figure>')
