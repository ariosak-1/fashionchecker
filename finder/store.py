"""Saved results: one JSON file kept on the repo's `results` branch.
The search workflow checks that branch out into data/ and pushes it back."""
import json
import os
import pathlib

PATH = pathlib.Path(os.environ.get("FF_STORE", "data/results.json"))


def load() -> dict:
    """{"looks": {look_id: name}, "results": {look_id: {listing_url: record}}, "last_run": ...}"""
    if PATH.exists():
        data = json.loads(PATH.read_text())
        data.setdefault("looks", {})
        data.setdefault("results", {})
        return data
    return {"looks": {}, "results": {}}


def save(data: dict):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1))
