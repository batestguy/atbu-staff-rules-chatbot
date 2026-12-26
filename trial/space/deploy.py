"""Create or update the trial Space, PUBLIC, on your own Hugging Face account.

Anyone can see it. It holds only untrained models and invented rules, never ATBU text:
    .venv\\Scripts\\python.exe trial/space/deploy.py --yes
"""
import sys
from pathlib import Path

from huggingface_hub import HfApi

HERE = Path(__file__).resolve().parent

if sys.argv[1:] != ["--yes"]:
    sys.exit(__doc__)
api = HfApi()
repo = f"{api.whoami()['name']}/small-model-speed-trial"
api.create_repo(repo, repo_type="space", space_sdk="gradio", space_hardware="zero-a10g", private=False, exist_ok=True)
api.upload_folder(repo_id=repo, repo_type="space", folder_path=HERE.parent / "requests", path_in_repo="requests")
api.upload_folder(repo_id=repo, repo_type="space", folder_path=HERE,
                  allow_patterns=["app.py", "requirements.txt", "README.md"])
print(f"https://huggingface.co/spaces/{repo}")
