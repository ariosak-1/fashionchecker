"""Publish the page to a public Hugging Face Space that holds no code.
The Space builds from space/Dockerfile, which pulls the code from this private
repo using GH_READ_TOKEN. The page itself asks for a password (FF_PASSWORD)."""
import os
import pathlib
import tempfile

from huggingface_hub import HfApi

for need in ("FF_PASSWORD", "GH_READ_TOKEN"):
    if not os.environ.get(need):
        raise SystemExit(f"Missing secret for {need}: add it in GitHub before deploying.")

api = HfApi(token=os.environ["HF_TOKEN"])
space = f"{api.whoami()['name']}/fashionfinder"
api.create_repo(space, repo_type="space", space_sdk="docker", private=False, exist_ok=True)
for key in ("HF_TOKEN", "GEMINI_API_KEY", "GEMINI_MODEL", "FF_PASSWORD", "GH_READ_TOKEN"):
    if os.environ.get(key):
        api.add_space_secret(space, key, os.environ[key])

with tempfile.TemporaryDirectory() as tmp:
    (pathlib.Path(tmp) / "Dockerfile").write_text(pathlib.Path("space/Dockerfile").read_text())
    # Hugging Face reads a Space's settings from this file; it lives only on the Space.
    (pathlib.Path(tmp) / "README.md").write_text("---\ntitle: Fashion Finder\nsdk: docker\napp_port: 7860\n---\n")
    (pathlib.Path(tmp) / "version.txt").write_text(os.environ.get("GITHUB_SHA", "local"))
    api.upload_folder(folder_path=tmp, repo_id=space, repo_type="space",
                      delete_patterns=["*", "**/*"], commit_message="update")
print(f"Deployed: https://huggingface.co/spaces/{space}")
