"""Step 2, the detail check: a vision AI compares a shortlisted listing photo
with the look's reference photos and checklist, and sorts it into
exact / same_collection / lookalike / no.

Uses Google Gemini's free allowance (GEMINI_API_KEY). Without a key the finder
still works, it just shows the DINOv2 shortlist unsorted.
"""
import io
import json
import os

from PIL import Image

# First that answers wins; the lite model is the fallback when the main one is busy.
MODELS = [m for m in (os.environ.get("GEMINI_MODEL"), "gemini-3.5-flash", "gemini-3.5-flash-lite") if m]
VERDICTS = ("exact", "same_collection", "lookalike", "no")

PROMPT = """You are an expert archive-fashion authenticator.
The first {n} images are reference photos of one specific garment: {name}.
{description}

Checklist of identifying details:
{checklist}
Ignore these differences, they come from styling or lighting:
{ignore}

The LAST image is a photo from a resale listing titled: "{title}".
Decide what the listing is:
- "exact": the same garment (same print AND same cut and details)
- "same_collection": a different garment that uses this exact print/fabric, or is unmistakably from the same designer AND same season
- "lookalike": anything else that looks similar, including the same designer from a different season or a different print
- "no": unrelated
Answer only JSON: {{"verdict": one of exact|same_collection|lookalike|no, "confidence": 0-1, "reason": one short sentence naming the details you checked}}"""


def _jpeg(im: Image.Image) -> bytes:
    im = im.convert("RGB")
    im.thumbnail((768, 768))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def _generate(client, parts, temperature):
    from google.genai import types
    last = None
    for model in MODELS:
        try:
            return client.models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=temperature))
        except Exception as e:
            last = e
    raise last


def available() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def judge(look: dict, ref_images: list, candidate: Image.Image, title: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    text = PROMPT.format(
        n=len(ref_images), name=look["name"], description=look.get("description", ""),
        checklist="\n".join(f"- {c}" for c in look.get("checklist", [])),
        ignore="\n".join(f"- {c}" for c in look.get("ignore", [])) or "- nothing",
        title=title[:160],
    )
    parts = [text] + [types.Part.from_bytes(data=_jpeg(im), mime_type="image/jpeg") for im in ref_images]
    parts.append(types.Part.from_bytes(data=_jpeg(candidate), mime_type="image/jpeg"))
    try:
        resp = _generate(client, parts, 0)
        out = json.loads(resp.text)
        if out.get("verdict") not in VERDICTS:
            out["verdict"] = "lookalike"
        return out
    except Exception as e:
        print(f"Detail check failed: {type(e).__name__}: {str(e)[:300]}")
        return {"verdict": "unchecked", "confidence": 0, "reason": f"Detail check failed: {type(e).__name__}"}


DESCRIBE = """You are an archive-fashion expert helping find one specific garment for sale on resale sites.
Name given by the owner: "{name}". Owner's notes: "{notes}".
The images are photos of this exact garment (runway, resale or close-ups).
Return JSON with:
- "name": a clear name (designer, season if known, garment)
- "description": 2 sentences describing exactly what it looks like
- "checklist": 4 to 6 short identifying details a seller's photo would show (print, cut, trims, closure, hardware)
- "ignore": differences caused by styling or lighting to ignore (may be empty)
- "queries": search phrases sellers would actually use, as {{"en": [6], "fr": [2], "it": [1], "ja": [3]}}; include designer and garment type, some with season or year, some describing the look without the designer."""


def describe(name: str, notes: str, images: list) -> dict | None:
    """Writes a look's checklist and search terms from its photos."""
    if not available():
        return None
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    parts = [DESCRIBE.format(name=name, notes=notes or "none")]
    parts += [types.Part.from_bytes(data=_jpeg(im), mime_type="image/jpeg") for im in images[:6]]
    try:
        resp = _generate(client, parts, 0.2)
        out = json.loads(resp.text)
        return out if isinstance(out.get("queries"), dict) else None
    except Exception as e:
        print(f"Couldn't write search terms: {type(e).__name__}: {str(e)[:300]}")
        return None
