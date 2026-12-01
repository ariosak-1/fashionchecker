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


def embed(im: Image.Image) -> torch.Tensor:
    proc, model, _ = _models()
    im = cut_out(im.convert("RGB"))
    with torch.no_grad():
        h = model(**proc(images=im, return_tensors="pt")).last_hidden_state
    v = torch.cat([h[:, 0], h[:, 1:].mean(1)], dim=-1)[0]
    return v / v.norm()


def fetch_image(url: str, timeout=20) -> Image.Image | None:
    try:
        r = requests.get(url, headers=UA, timeout=timeout)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        im.thumbnail((768, 768))
        return im
    except Exception:
        return None


def reference_vectors_from_images(images) -> torch.Tensor:
    return torch.stack([embed(im) for im in images])


def score(vec: torch.Tensor, refs: torch.Tensor) -> float:
    return float((refs @ vec).max())
