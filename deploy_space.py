"""Publish this repo as a private Hugging Face Space (run by GitHub Actions)."""
import os

from huggingface_hub import HfApi

if not os.environ.get("FF_PASSWORD"):
    raise SystemExit("Add an FF_PASSWORD secret first: the page is public, so it needs a password.")
api = HfApi(token=os.environ["HF_TOKEN"])
space = f"{api.whoami()['name']}/fashionfinder"
api.create_repo(space, repo_type="space", space_sdk="docker", private=False, exist_ok=True)
for key in ("HF_TOKEN", "GEMINI_API_KEY", "GEMINI_MODEL", "FF_PASSWORD"):
    if os.environ.get(key):
        api.add_space_secret(space, key, os.environ[key])
api.upload_folder(folder_path=".", repo_id=space, repo_type="space",
                  ignore_patterns=[".git/*", ".github/*", "__pycache__/*", "results.json"])
print(f"Deployed: https://huggingface.co/spaces/{space}")
