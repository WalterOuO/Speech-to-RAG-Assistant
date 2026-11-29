"""Contact sheets: python grid.py <dir> <prefix> <out-prefix> [per=20] [cols=4]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

d, prefix, outp = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
per = int(sys.argv[4]) if len(sys.argv) > 4 else 20
cols = int(sys.argv[5]) if len(sys.argv) > 5 else 4
files = sorted(d.glob(prefix + "-*.jpg"))
for k in range(0, len(files), per):
    chunk = files[k:k + per]
    ims = [Image.open(f) for f in chunk]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 6), rows * (h + 22)), "white")
    dr = ImageDraw.Draw(sheet)
    for i, (f, im) in enumerate(zip(chunk, ims)):
        x, y = (i % cols) * (w + 6), (i // cols) * (h + 22)
        sheet.paste(im, (x, y + 18))
        dr.text((x + 2, y + 2), f.stem.split("-")[-1], fill="red")
    sheet.save(f"{outp}-{k // per + 1}.jpg", quality=80)
    print(f"{outp}-{k // per + 1}.jpg")
