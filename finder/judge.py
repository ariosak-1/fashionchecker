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

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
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
- "same_collection": same print or clearly the same season and designer, but a different garment
- "lookalike": similar look but not this designer or collection
- "no": unrelated
Answer only JSON: {{"verdict": one of exact|same_collection|lookalike|no, "confidence": 0-1, "reason": one short sentence naming the details you checked}}"""


def _jpeg(im: Image.Image) -> bytes:
    im = im.convert("RGB")
    im.thumbnail((768, 768))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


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
        resp = client.models.generate_content(
            model=MODEL, contents=parts,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0),
        )
        out = json.loads(resp.text)
        if out.get("verdict") not in VERDICTS:
            out["verdict"] = "lookalike"
        return out
    except Exception as e:
        print(f"Detail check failed: {type(e).__name__}: {str(e)[:300]}")
        return {"verdict": "unchecked", "confidence": 0, "reason": f"Detail check failed: {type(e).__name__}"}
