"""Export only the gateway's code and dependencies into an empty build context."""

import sys
from pathlib import Path
from shutil import copyfile

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=False)
for name in [
    "claims/flow.py",
    "claims/__init__.py",
    "cloud/gateway.py",
    "requirements.txt",
    "cloud/gateway.Dockerfile",
]:
    target = dest / ("Dockerfile" if name.endswith(".Dockerfile") else name)
    target.parent.mkdir(exist_ok=True)
    copyfile(root / name, target)
