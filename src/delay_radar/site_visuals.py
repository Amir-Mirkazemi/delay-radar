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
.hero .sun circle{fill:var(--mid)}.hero .sun .rays{stroke:var(--mid);stroke-width:2.5;stroke-linecap:round}
.hero .cloud{fill:var(--line)}.hero.High .cloud{fill:var(--muted)}.hero.High .cloud-a,.hero.High .cloud-b{opacity:.55}
.hero .rain line{stroke:var(--muted);stroke-width:1.6;stroke-linecap:round;opacity:.7}
.hero .bolt{fill:var(--mid);opacity:0}
@keyframes drift{from{transform:translateX(-80px)}to{transform:translateX(620px)}}
@keyframes fall{from{transform:translateY(-14px);opacity:0}30%{opacity:.8}to{transform:translateY(60px);opacity:0}}
@keyframes flash{0%,88%,94%,100%{opacity:0}90%,92%{opacity:1}}
@keyframes spin{to{transform:rotate(360deg)}}
.hero .cloud-a{animation:drift 70s linear infinite}.hero .cloud-b{animation:drift 95s linear -40s infinite}
.hero .rain line{animation:fall 1.1s linear infinite}
.hero .rain line:nth-child(2n){animation-delay:-.4s}.hero .rain line:nth-child(3n){animation-delay:-.8s}
.hero .bolt{animation:flash 7s linear infinite}
.hero .rays{transform-box:fill-box;transform-origin:center;animation:spin 60s linear infinite}
@media (prefers-reduced-motion:reduce){
.hero .plane{animation:none;transform:translate(300px,115px)}
.hero .lights circle{animation:none}
.hero .cloud-a,.hero .cloud-b,.hero .rain line,.hero .bolt,.hero .rays{animation:none}
.hero .cloud-a{transform:translateX(90px)}.hero .cloud-b{transform:translateX(330px)}}
@media print{.hero{display:none}}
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
@media (prefers-reduced-motion:reduce){.radar .sweep{animation:none;display:none}}
@media print{.radar .sweep{display:none}}
.map{margin:22px 0 0}
.map svg{display:block;width:100%;max-width:640px;height:auto;margin:0 auto}
.map .land{fill:var(--panel);stroke:var(--muted);stroke-opacity:.45;stroke-width:1.5;stroke-linejoin:round}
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
.map figcaption{color:var(--muted);font-size:.85rem;text-align:center;margin-top:4px}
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
                 f'{pin_mark(h["level"], x, y)}'
                 f'<text class="lbl" x="{x + 14}" y="{y + 5}"><tspan class="code">{escape(h["hub"])}</tspan>'
                 f'<tspan class="pct" dx="6">{pct}%</tspan></text></g>')
    label = "Map of the hubs, worst reading at each: " + "; ".join(said)
    return (f'<figure class="map"><svg viewBox="0 0 {us_map.WIDTH} {us_map.HEIGHT}" role="img" '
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
                    f'<text class="tick" x="{RADAR_MID + 3}" y="{RADAR_MID - radar_radius(v) - 3:.1f}">{label}</text>'
                    for v, label in ((low_below, f"{low_below}%"), (high_from, f"{high_from}%"), (RADAR_MAX, f"{RADAR_MAX}%+")))
    blips, said = "", []
    for i, h in enumerate(sorted(hubs, key=lambda h: h["hub"])):
        angle = math.radians(-90 + 360 * i / len(hubs) + 18)
        r, pct = radar_radius(h["pct"]), int(h["pct"])
        x, y = RADAR_MID + r * math.cos(angle), RADAR_MID + r * math.sin(angle)
        dx = 12 if math.cos(angle) >= 0 else -12
        anchor = "start" if dx > 0 else "end"
        said.append(f'{h["hub"]} {pct}% {h["level"]}')
        blips += (f'<g class="blip {escape(h["level"])}"><circle cx="{x:.1f}" cy="{y:.1f}" r="7"/>'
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


def _cloud(cls: str, y: int, scale: float) -> str:
    return (f'<g class="{cls}"><g transform="translate(0 {y}) scale({scale})">'
            '<ellipse class="cloud" cx="0" cy="0" rx="30" ry="9"/><circle class="cloud" cx="-10" cy="-7" r="10"/>'
            '<circle class="cloud" cx="7" cy="-10" r="13"/></g></g>')


def sky(level: str | None) -> str:
    """What is in the sky behind the plane: sun when calm, drifting clouds when moderate, dark clouds
    with rain and now and then a flash of lightning when high. Nothing for an unknown level."""
    if level == "Low":
        rays = "".join(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}"/>' for x, y, x2, y2 in
                       [(440, 8, 440, 16), (440, 64, 440, 56), (412, 36, 420, 36), (468, 36, 460, 36),
                        (420, 16, 426, 22), (460, 56, 454, 50), (460, 16, 454, 22), (420, 56, 426, 50)])
        return f'<g class="sun"><g class="rays">{rays}</g><circle cx="440" cy="36" r="13"/></g>'
    if level == "Moderate":
        return _cloud("cloud-a", 34, 1.0) + _cloud("cloud-b", 70, 0.7)
    if level == "High":
        drops = "".join(f'<line x1="{x}" y1="64" x2="{x - 3}" y2="74"/>' for x in range(300, 480, 18))
        return (_cloud("cloud-a", 40, 1.7) + _cloud("cloud-b", 58, 1.3)
                + f'<g class="rain">{drops}</g>'
                + '<path class="bolt" d="M392 62L382 84H391L385 104L402 76H392L398 62Z"/>')
    return ""


def hero(level: str | None = None) -> str:
    """A decorative banner: a plane glides down the approach, lands, rolls out and fades, on a loop,
    under a sky that matches the network's mood. It carries no information (the numbers are all in
    text), so it is hidden from screen readers."""
    lights = "".join(f'<circle cx="{x}" cy="137" r="2.2" style="animation-delay:{i * 0.2:.1f}s"/>'
                     for i, x in enumerate(range(250, 520, 30)))
    cls = f"hero {level}" if level in ("Low", "Moderate", "High") else "hero"
    return (f'<figure class="{cls}" aria-hidden="true"><svg viewBox="0 0 520 150" focusable="false">'
            f'{sky(level)}<path class="glide" d="M10 40C120 62 220 96 300 118"/>'
            '<line class="ground" x1="0" y1="132" x2="520" y2="132"/>'
            '<rect class="runway" x="230" y="125" width="290" height="14"/>'
            '<line class="centerline" x1="240" y1="132" x2="515" y2="132"/>'
            f'<g class="lights">{lights}</g>{PLANE}</svg></figure>')
