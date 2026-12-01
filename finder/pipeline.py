"""One search run, used by both the Search-now button and the daily job.

collect listings -> skip ones already seen -> DINOv2 scores every photo ->
the closest TOP_K get the detail check -> save -> return what's new.
"""
import json
import os
import pathlib
import time

from PIL import Image

from . import judge, match, sources, store

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOKS = ROOT / "looks"
TOP_K = int(os.environ.get("FF_TOP_K", "20"))
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def list_looks() -> dict:
    return {d.name: json.loads((d / "look.json").read_text())["name"]
            for d in sorted(LOOKS.iterdir()) if (d / "look.json").exists()}


def load_look(look_id: str):
    d = LOOKS / look_id
    look = json.loads((d / "look.json").read_text())
    refs = sorted(p for p in d.iterdir() if p.suffix.lower() in IMG_EXT)
    return look, refs


def run(look_id: str, extra_refs: list | None = None, log=print, sites=None) -> list[dict]:
    look, ref_paths = load_look(look_id)
    ref_images = [Image.open(p).convert("RGB") for p in ref_paths] + list(extra_refs or [])
    log(f"Searching for: {look['name']} ({len(ref_images)} reference photos)")

    data = store.load()
    seen = data.setdefault(look_id, {})

    listings = sources.collect_sync(look["queries"], log=log, sites=sites)
    fresh = [l for l in listings if l.url not in seen]
    log(f"{len(listings)} listings found, {len(fresh)} not seen before")
    if not fresh:
        log("Nothing new since the last search")
        return []

    log("Loading image model…")
    refs = match.reference_vectors_from_images(ref_images)
    scored = []
    for i, l in enumerate(fresh, 1):
        im = match.fetch_image(l.image_url)
        if im is None:
            continue
        scored.append((match.score(match.embed(im), refs), l, im))
        if i % 25 == 0:
            log(f"Scanned {i}/{len(fresh)} photos")
    scored.sort(key=lambda t: t[0], reverse=True)

    now = time.strftime("%Y-%m-%d %H:%M")
    new = []
    check = judge.available()
    if not check:
        log("No GEMINI_API_KEY: showing the closest photos without the detail check")
    for rank, (s, l, im) in enumerate(scored):
        rec = {**l.to_dict(), "score": round(s, 3), "first_seen": now}
        if rank < TOP_K:
            if check:
                rec.update(judge.judge(look, ref_images, im, l.title))
            else:
                rec.update(verdict="unchecked", reason="Closest by image match")
            new.append(rec)
        else:
            rec["verdict"] = "not_shortlisted"
        seen[rec["url"]] = rec
    store.save(data)
    hits = [r for r in new if r["verdict"] in ("exact", "same_collection")]
    log(f"Done: {len(new)} checked, {len(hits)} worth a look")
    return new


def saved_results(look_id: str) -> list[dict]:
    rows = [r for r in store.load().get(look_id, {}).values() if r.get("verdict") != "not_shortlisted"]
    order = {"exact": 0, "same_collection": 1, "unchecked": 2, "lookalike": 3, "no": 4}
    return sorted(rows, key=lambda r: (order.get(r.get("verdict"), 5), -r.get("score", 0)))
