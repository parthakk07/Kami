"""Generate the animated README banners: assets/readme/hero.svg and how-it-works.svg.

    .venv/bin/python tools/readme_svgs.py

Pure SVG + CSS @keyframes (GitHub strips scripts), system fonts, light and dark via
prefers-color-scheme. Colors match static/style.css.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "readme"
SERIF = "'Iowan Old Style','Charter','Georgia','Times New Roman',serif"
SANS = "-apple-system,'Segoe UI','Helvetica Neue',Arial,sans-serif"

THEME = """
  .bg{fill:#f6f4ef;stroke:#e6e2d9}
  .sheet{fill:#fffdf9;stroke:#e6e2d9}
  .ink{fill:#1f1d1a}.ink2{fill:#55514a}.ink3{fill:#8b867c}
  .ln{fill:#d7d2c6}.hd{fill:#8b867c}.rule{stroke:#e6e2d9}
  .amber{fill:rgba(226,158,30,.34)}.amber-l{fill:#c4860c}
  .yellow{fill:rgba(246,222,70,.55)}
  .violet{fill:rgba(132,104,196,.24)}.violet-l{fill:#7a62b5}.violet-s{stroke:#7a62b5}
  .teal{fill:rgba(34,146,136,.22)}.teal-l{fill:#23877d}
  .study{fill:#a9482b}.read{fill:#3c6a4e}.skim{fill:#5f7387}.skip{fill:#a8a397}
  .tagbox{fill:#fffdf9;stroke:#d7d2c6}
  .card{fill:#fffdf9;stroke:#d7d2c6}
  @media (prefers-color-scheme: dark){
    .bg{fill:#141210;stroke:#2c2823}
    .sheet{fill:#1c1a17;stroke:#2c2823}
    .ink{fill:#ece7df}.ink2{fill:#b7b1a6}.ink3{fill:#8a8378}
    .ln{fill:#3d3830}.hd{fill:#8a8378}.rule{stroke:#2c2823}
    .amber{fill:rgba(226,158,30,.42)}.amber-l{fill:#e0a84a}
    .yellow{fill:rgba(232,206,64,.38)}
    .violet{fill:rgba(166,140,220,.36)}.violet-l{fill:#b39ae0}.violet-s{stroke:#b39ae0}
    .teal{fill:rgba(64,176,166,.34)}.teal-l{fill:#5ec4b8}
    .study{fill:#e08a6c}.read{fill:#7dba90}.skim{fill:#8aa0b5}.skip{fill:#9a948a}
    .tagbox{fill:#1c1a17;stroke:#3d3830}
    .card{fill:#24211c;stroke:#3d3830}
  }
  @media (prefers-reduced-motion: reduce){ *{animation:none !important} }
"""


def hero() -> str:
    W, H, T = 1200, 420, 10  # T: loop seconds (sweeps ~8s, then hold and restart)
    css = [THEME, f"""
  text{{font-family:{SANS}}}
  .serif{{font-family:{SERIF}}}
  .sw{{transform-box:fill-box;transform-origin:left center}}
  .draw{{transform-box:fill-box;transform-origin:left center;animation:draw .9s ease-out both}}
  @keyframes draw{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
  .loop{{animation:loop {T}s linear infinite}}
  @keyframes loop{{0%,93%{{opacity:1}}98%,100%{{opacity:0}}}}
  .stamp{{transform-box:fill-box;transform-origin:center}}
"""]
    els = []

    def sweep(name, start, end):
        a, b = start / T * 100, end / T * 100
        css.append(f"@keyframes {name}{{0%,{a:.1f}%{{transform:scaleX(0)}}{b:.1f}%,100%{{transform:scaleX(1)}}}}"
                   f".{name}{{animation:{name} {T}s cubic-bezier(.4,0,.2,1) infinite}}")

    def fade(name, start, end, rise=True):
        a, b = start / T * 100, end / T * 100
        move = "translateY(6px)" if rise else "scale(1.35)"
        css.append(f"@keyframes {name}{{0%,{a:.1f}%{{opacity:0;transform:{move}}}{b:.1f}%,100%{{opacity:1;transform:none}}}}"
                   f".{name}{{animation:{name} {T}s ease-out infinite}}")

    # frame
    els.append(f'<rect class="bg" x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/>')

    # left: wordmark, tagline, legend
    sweep("wm", 0.2, 1.0)
    els.append('<g>'
               '<rect class="amber sw wm" x="78" y="150" width="168" height="26" rx="3"/>'
               f'<text class="ink serif" x="76" y="170" font-size="84" font-weight="600" letter-spacing="-2">Kami</text>'
               '</g>')
    els.append('<text class="ink2 serif" x="80" y="224" font-size="25">Read papers like someone</text>'
               '<text class="ink2 serif" x="80" y="256" font-size="25">already highlighted them.</text>')
    legend = [("amber", "Key claim"), ("yellow", "Important"), ("violet", "Complex"), ("teal", "Definition")]
    x = 80
    for cls, label in legend:
        els.append(f'<rect class="{cls}" x="{x}" y="306" width="18" height="11" rx="2"/>'
                   f'<text class="ink3" x="{x+26}" y="316" font-size="13">{label}</text>')
        x += 26 + len(label) * 7.4 + 22
    els.append('<text class="ink3" x="80" y="350" font-size="13" letter-spacing=".6">PDF  ·  ARXIV  ·  IMAGE  ·  WEB ARTICLE</text>')

    # right: the paper page
    px, py, pw, ph = 560, 34, 380, 352
    els.append(f'<rect class="sheet" x="{px}" y="{py}" width="{pw}" height="{ph}" rx="3"/>')
    tx, tw = px + 92, pw - 120  # text column
    labels = [("read", "READ", 64), ("study", "STUDY", 62), ("skim", "SKIM", 56), ("skip", "SKIP", 52)]
    # (block, line) -> highlight
    marks = {(0, 1): ("amber", 1.4, 2.3), (0, 2): ("amber", 2.3, 2.8), (1, 0): ("yellow", 3.1, 3.9),
             (1, 2): ("violet", 4.2, 5.0), (2, 1): ("teal", 6.2, 7.0)}
    widths = [[1, .96, .62], [.98, 1, .9], [.94, .99, .7], [1, .97, .55]]
    y = py + 32
    hl, lines, tags = [], [], []
    violet_y = None
    delay = 0.0
    for bi in range(4):
        hw = [118, 150, 96, 132][bi]
        lines.append(f'<rect class="hd draw" style="animation-delay:{delay:.2f}s" x="{tx}" y="{y}" width="{hw}" height="7" rx="2"/>')
        cls, word, tw_ = labels[bi]
        st = 7.3 + bi * 0.28
        fade(f"tg{bi}", st, st + 0.25, rise=False)
        tags.append(f'<g class="stamp tg{bi}"><rect class="tagbox" x="{px+14}" y="{y-6}" width="{tw_}" height="19" rx="4"/>'
                    f'<circle class="{cls}" cx="{px+25}" cy="{y+3.5}" r="3"/>'
                    f'<text class="{cls}" x="{px+33}" y="{y+7.5}" font-size="10" font-weight="600" letter-spacing=".8">{word}</text></g>')
        y += 22
        for li in range(3):
            w = tw * widths[bi][li]
            delay += 0.05
            if (bi, li) in marks:
                c, s, e = marks[(bi, li)]
                name = f"h{bi}{li}"
                sweep(name, s, e)
                under = {"amber": "amber-l", "violet": "violet-l", "teal": "teal-l"}.get(c)
                g = f'<g class="sw {name}"><rect class="{c}" x="{tx-3}" y="{y-4}" width="{w+6}" height="13" rx="2"/>'
                if under:
                    g += f'<rect class="{under}" x="{tx-3}" y="{y+7.5}" width="{w+6}" height="1.5"/>'
                hl.append(g + "</g>")
                if c == "violet":
                    violet_y = y + 2.5
            lines.append(f'<rect class="ln draw" style="animation-delay:{delay:.2f}s" x="{tx}" y="{y}" width="{w:.1f}" height="5" rx="2"/>')
            y += 14
        y += 16
        delay += 0.08

    assert y - 16 <= py + ph - 12, f"page content overflows the sheet: {y} > {py + ph}"

    # note card beside the violet line
    fade("note", 5.2, 5.8)
    cx, cy = px + pw + 22, violet_y - 46
    note = (f'<g class="note">'
            f'<rect class="violet-l" x="{px+pw-26}" y="{violet_y-0.5}" width="48" height="1"/>'
            f'<rect class="card" x="{cx}" y="{cy}" width="214" height="92" rx="8"/>'
            f'<text class="violet-l" x="{cx+16}" y="{cy+24}" font-size="10" font-weight="600" letter-spacing="1">COMPLEX ARGUMENT</text>'
            f'<text class="ink serif" x="{cx+16}" y="{cy+47}" font-size="14.5">Older models pay more to link</text>'
            f'<text class="ink serif" x="{cx+16}" y="{cy+66}" font-size="14.5">far-apart words. Attention</text>'
            f'<text class="ink serif" x="{cx+16}" y="{cy+85}" font-size="14.5">does it in one step.</text>'
            f'</g>')

    body = "".join(els) + "".join(lines) + '<g class="loop">' + "".join(hl) + note + "".join(tags) + "</g>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="t d"><title id="t">Kami</title><desc id="d">A paper page fills with grey text lines; '
            f'amber, yellow, violet and teal highlights sweep across lines, a note card explains the violet passage '
            f'in plain English, and STUDY, READ, SKIM and SKIP labels stamp into the margin.</desc>'
            f'<style>{"".join(css)}</style>{body}</svg>\n')


def pipeline() -> str:
    W, H, T = 1200, 360, 8
    stages = [("01", "Input", ["PDF, arXiv link,", "image or web page"]),
              ("02", "Parse", ["PyMuPDF words,", "RapidOCR for images"]),
              ("03", "Signals", ["equations, new terms,", "citations per section"]),
              ("04", "LLM passes", ["claims, then each", "section, then the plan"]),
              ("05", "Spans", ["quotes matched back", "to the exact words"]),
              ("06", "Reader", ["highlights, notes,", "reading plan"])]
    bw, gap, x0, by, bh = 160, 34, 35, 112, 126
    track_y = 286
    css = [THEME, f"""
  text{{font-family:{SANS}}}
  .serif{{font-family:{SERIF}}}
  .box{{fill:#fffdf9;stroke:#d7d2c6}}
  .on{{fill:rgba(226,158,30,.16);stroke:#c4860c}}
  .bar{{fill:#c4860c}}
  .trk{{stroke:#d7d2c6}}
  .node{{fill:#f6f4ef;stroke:#bdb7aa}}
  .dot{{fill:#1f1d1a}}
  @media (prefers-color-scheme: dark){{
    .box{{fill:#1c1a17;stroke:#3d3830}}
    .on{{fill:rgba(226,158,30,.09);stroke:#e0a84a}}
    .bar{{fill:#e0a84a}}
    .trk{{stroke:#3d3830}}
    .node{{fill:#141210;stroke:#5a544a}}
    .dot{{fill:#ece7df}}
  }}
"""]
    els = [f'<rect class="bg" x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="14"/>',
           '<text class="ink3" x="36" y="62" font-size="12" font-weight="600" letter-spacing="1.4">HOW IT WORKS</text>',
           f'<text class="ink serif" x="36" y="88" font-size="21">One document model from file to highlighted page</text>']
    centers = [x0 + i * (bw + gap) + bw / 2 for i in range(len(stages))]
    # timing: dot sits at node i at t_i, moves between
    hold, move = 0.55, 0.55
    times = [0.3 + i * (hold + move) for i in range(len(stages))]
    end_t = times[-1] + hold + 0.9  # hold on the lit pipeline, then restart
    assert end_t <= T
    pct = lambda t: t / T * 100
    kf = []
    for i, cx in enumerate(centers):
        dx = cx - centers[0]
        kf.append(f"{pct(times[i]):.2f}%,{pct(times[i] + hold):.2f}%{{transform:translateX({dx:.1f}px)}}")
    css.append(f"@keyframes run{{0%{{transform:translateX(0);opacity:0}}{pct(0.25):.2f}%{{opacity:1}}"
               + "".join(kf) +
               f"{pct(end_t):.2f}%{{opacity:1;transform:translateX({centers[-1]-centers[0]:.1f}px)}}"
               f"{pct(end_t + 0.3):.2f}%,100%{{opacity:0;transform:translateX({centers[-1]-centers[0]:.1f}px)}}}}"
               f".dotg{{animation:run {T}s ease-in-out infinite}}")
    els.append(f'<line class="trk" x1="{centers[0]}" y1="{track_y}" x2="{centers[-1]}" y2="{track_y}" stroke-width="1"/>')
    for i, ((num, title, sub), cx) in enumerate(zip(stages, centers)):
        x = cx - bw / 2
        a, b = pct(times[i]), pct(end_t + 0.3)
        css.append(f"@keyframes lit{i}{{0%,{a - 0.01:.2f}%{{opacity:0}}{a + 2:.2f}%,{b - 2:.2f}%{{opacity:1}}{b:.2f}%,100%{{opacity:0}}}}"
                   f".lit{i}{{animation:lit{i} {T}s ease-out infinite}}")
        els.append(f'<rect class="box" x="{x}" y="{by}" width="{bw}" height="{bh}" rx="8"/>'
                   f'<g class="lit{i}"><rect class="on" x="{x}" y="{by}" width="{bw}" height="{bh}" rx="8"/>'
                   f'<rect class="bar" x="{x+16}" y="{by}" width="28" height="2"/></g>'
                   f'<text class="ink3" x="{x+16}" y="{by+30}" font-size="11" font-weight="600" letter-spacing="1">{num}</text>'
                   f'<text class="ink serif" x="{x+16}" y="{by+60}" font-size="20">{title}</text>'
                   f'<text class="ink2" x="{x+16}" y="{by+88}" font-size="12.5">{sub[0]}</text>'
                   f'<text class="ink2" x="{x+16}" y="{by+106}" font-size="12.5">{sub[1]}</text>'
                   f'<line class="trk" x1="{cx}" y1="{by+bh}" x2="{cx}" y2="{track_y-6}" stroke-width="1" stroke-dasharray="2 4"/>'
                   f'<circle class="node" cx="{cx}" cy="{track_y}" r="5"/>')
    els.append(f'<g class="dotg"><circle class="dot" cx="{centers[0]}" cy="{track_y}" r="6"/></g>')
    els.append(f'<text class="ink3" x="36" y="{H-26}" font-size="12.5">Each quote the model gives back is matched to the exact words on the page, '
               f'so every highlight sits on real text.</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="t d"><title id="t">How Kami works</title><desc id="d">A dot travels through six stages, '
            f'lighting each one: input, parse with PyMuPDF or OCR, signals, LLM passes for claims, sections and the plan, '
            f'span matching, and the reader.</desc><style>{"".join(css)}</style>{"".join(els)}</svg>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in (("hero.svg", hero()), ("how-it-works.svg", pipeline())):
        (OUT / name).write_text(svg)
        print(name, len(svg.encode()), "bytes")
