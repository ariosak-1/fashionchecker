"""Saved results, shared by the Search-now button and the daily run.

Kept as one JSON file in a private Hugging Face dataset
(<your-hf-name>/fashionfinder-data). Without HF_TOKEN it falls back to a local
file, which is handy for testing.
"""
import json
import os
import pathlib
import time

LOCAL = pathlib.Path(os.environ.get("FF_LOCAL_STORE", "results.json"))
FILE = "results.json"


def _api():
    token = os.environ.get("HF_TOKEN")
    if not token:
        return None, None
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    repo = os.environ.get("FF_DATA_REPO") or f"{api.whoami()['name']}/fashionfinder-data"
    api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
    return api, repo


def load() -> dict:
    """{look_id: {listing_url: record}}"""
    api, repo = _api()
    if api is None:
        return json.loads(LOCAL.read_text()) if LOCAL.exists() else {}
    from huggingface_hub import hf_hub_download
    try:
        path = hf_hub_download(repo, FILE, repo_type="dataset", token=api.token, force_download=True)
        return json.loads(pathlib.Path(path).read_text())
    except Exception:
        return {}


def save(data: dict):
    body = json.dumps(data, ensure_ascii=False, indent=1)
    api, repo = _api()
    if api is None:
        LOCAL.write_text(body)
        return
    api.upload_file(path_or_fileobj=body.encode(), path_in_repo=FILE, repo_id=repo,
                    repo_type="dataset", commit_message=f"results {time.strftime('%Y-%m-%d %H:%M')}")
