"""Survey shapes per slide: python survey.py deck.pptx [first] [last] [--text]"""
import sys
from collections import Counter
from pptx import Presentation
from pptx.util import Emu

p = Presentation(sys.argv[1])
a, b = int(sys.argv[2]), int(sys.argv[3])
full = "--text" in sys.argv
for n in range(a, b + 1):
    s = p.slides[n - 1]
    kinds, fonts, colors, sizes = Counter(), Counter(), Counter(), Counter()
    texts = []
    for sh in s.shapes:
        kinds[str(sh.shape_type).split(".")[-1].split(" ")[0]] += 1
        frames = []
        if sh.has_text_frame:
            frames.append(sh.text_frame)
        if sh.has_table:
            frames += [c.text_frame for r in sh.table.rows for c in r.cells]
        for tf in frames:
            for para in tf.paragraphs:
                for r in para.runs:
                    fonts[r.font.name] += 1
                    sizes[r.font.size.pt if r.font.size else None] += 1
                    try:
                        colors[str(r.font.color.rgb) if r.font.color and r.font.color.type is not None else None] += 1
                    except Exception:
                        colors["theme"] += 1
        if full:
            pos = f"[{Emu(sh.left).inches:.2f},{Emu(sh.top).inches:.2f} {Emu(sh.width).inches:.2f}x{Emu(sh.height).inches:.2f}]"
            if sh.has_text_frame and sh.text_frame.text.strip():
                texts.append(f"    {sh.shape_type} {pos} {sh.text_frame.text!r}")
            elif sh.has_table:
                texts.append(f"    TABLE {pos} " + " || ".join(" | ".join(c.text for c in r.cells) for r in sh.table.rows))
            else:
                texts.append(f"    {sh.shape_type} {pos} {sh.name}")
    print(f"{n:3d} {s.slide_layout.name[:14]:14s} {dict(kinds)} fonts={dict(fonts)} sizes={dict(sizes)} colors={dict(colors)}")
    for t in texts:
        print(t)
