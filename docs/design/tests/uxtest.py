"""Screenshot tests for UI iterations.

usage: python uxtest.py out_prefix img1.png [img2.png ...]
- complexity: edge density (share of pixels with a strong Sobel gradient) and Hasler-Suesstrunk colourfulness,
  the two predictors Reinecke & Gajos (CHI 2013) used for first-impression appeal (lower = calmer).
- squint: Gaussian blur, to see what stands out first (R10).
- deuteranopia: Machado et al. 2009 simulation, severity 1 (R4).
Writes one montage per test: <prefix>_squint.png, <prefix>_deuter.png; prints the metrics.
"""
import sys

import numpy as np
from PIL import Image, ImageFilter

MACHADO_DEUTER = np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]])


def metrics(im: Image.Image) -> dict:
    g = np.asarray(im.convert("L"), dtype=float)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    edge = float((np.hypot(gx, gy) > 40).mean())
    rgb = np.asarray(im.convert("RGB"), dtype=float)
    rg = rgb[..., 0] - rgb[..., 1]
    yb = 0.5 * (rgb[..., 0] + rgb[..., 1]) - rgb[..., 2]
    colorful = float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))
    return {"edge_density_%": round(100 * edge, 2), "colourfulness": round(colorful, 1)}


def deuter(im: Image.Image) -> Image.Image:
    a = np.asarray(im.convert("RGB"), dtype=float) / 255.0
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    sim = np.clip(lin @ MACHADO_DEUTER.T, 0, 1)
    out = np.where(sim <= 0.0031308, sim * 12.92, 1.055 * sim ** (1 / 2.4) - 0.055)
    return Image.fromarray((out * 255).round().astype("uint8"))


def montage(imgs: list[Image.Image], width: int = 720) -> Image.Image:
    small = [i.resize((width, round(i.height * width / i.width))) for i in imgs]
    out = Image.new("RGB", (width * len(small) + 10 * (len(small) - 1), max(i.height for i in small)), "white")
    x = 0
    for i in small:
        out.paste(i, (x, 0))
        x += width + 10
    return out


if __name__ == "__main__":
    prefix, paths = sys.argv[1], sys.argv[2:]
    ims = [Image.open(p).convert("RGB") for p in paths]
    for p, im in zip(paths, ims):
        print(p.rsplit("/", 1)[-1], metrics(im))
    montage([im.filter(ImageFilter.GaussianBlur(9)) for im in ims]).save(prefix + "_squint.png")
    montage([deuter(im) for im in ims]).save(prefix + "_deuter.png")
    montage(ims).save(prefix + "_side.png")
