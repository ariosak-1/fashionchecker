"""Step 1, the fast net: DINOv2 image fingerprints on background-removed photos.

In the FW03 test this was the best free setup: it ranked the runway shots above
every red-jacket decoy and mostly above the same-print sibling jacket.
A listing's score is its best similarity to any of the look's reference photos.
"""
import io
from functools import lru_cache

import requests
import torch
from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}


@lru_cache(maxsize=1)
def _models():
    from rembg import new_session
    from transformers import AutoImageProcessor, AutoModel
    proc = AutoImageProcessor.from_pretrained("facebook/dinov2-base")
    model = AutoModel.from_pretrained("facebook/dinov2-base").eval()
    return proc, model, new_session("u2net")


def cut_out(im: Image.Image) -> Image.Image:
    """Remove the background (stage, room, mannequin stand) and crop to the subject."""
    from rembg import remove
    _, _, sess = _models()
    cut = remove(im, session=sess)
    alpha = cut.split()[-1]
    white = Image.new("RGB", cut.size, (255, 255, 255))
    white.paste(cut, mask=alpha)
    box = alpha.getbbox()
    return white.crop(box) if box else white


def embed_batch(images, cut=True) -> torch.Tensor:
    """Fingerprints for many photos at once. cut=False skips background removal (fast first pass)."""
    proc, model, _ = _models()
    images = [cut_out(im.convert("RGB")) if cut else im.convert("RGB") for im in images]
    out = []
    for i in range(0, len(images), 16):
        with torch.no_grad():
            h = model(**proc(images=images[i:i + 16], return_tensors="pt")).last_hidden_state
        v = torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=-1)
        out.append(v / v.norm(dim=-1, keepdim=True))
    return torch.cat(out) if out else torch.empty(0)


def embed(im: Image.Image, cut=True) -> torch.Tensor:
    return embed_batch([im], cut)[0]


def fetch_images(urls, workers=16):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(fetch_image, urls))


def fetch_image(url: str, timeout=20) -> Image.Image | None:
    try:
        r = requests.get(url, headers=UA, timeout=timeout)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        im.thumbnail((768, 768))
        return im
    except Exception:
        return None


def reference_vectors_from_images(images, cut=True) -> torch.Tensor:
    return embed_batch(images, cut)


def score(vec: torch.Tensor, refs: torch.Tensor) -> float:
    return float((refs @ vec).max())
