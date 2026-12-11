import sys, pymupdf
from PIL import Image
pdf, out, start, count = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
d = pymupdf.open(pdf)
ims = []
for i in range(start, min(start + count, len(d))):
    pix = d[i].get_pixmap(dpi=55)
    ims.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
cols = 4
w, h = ims[0].size
sheet = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)), "white")
for k, im in enumerate(ims):
    sheet.paste(im, ((k % cols) * w, (k // cols) * h))
sheet.save(out)
