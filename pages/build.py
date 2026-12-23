"""Build a static demo from an allowlist. Never copy the local database."""

import base64
import hashlib
import json
import re
import sys
import tarfile
import tempfile
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from claims import store  # noqa: E402
from claims.flow import POLICIES  # noqa: E402

source = ROOT / "claims/static"
pages = ROOT / "pages"
output = Path(sys.argv[1])
output.mkdir(parents=True, exist_ok=False)
endpoint_file = pages / "gateway.txt"
endpoint = (
    endpoint_file.read_text(encoding="utf-8").strip() if endpoint_file.exists() else ""
)
if endpoint and not re.fullmatch(r"https://[a-z0-9-]+\.up\.railway\.app", endpoint):
    raise ValueError("Expected the fixed HTTPS Railway gateway origin")
pdf_archive = Path(sys.argv[2])
integrity = "vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXoxw3HG907WHOg1JYOvLhP756boddFxpA=="
if hashlib.sha512(pdf_archive.read_bytes()).digest() != base64.b64decode(integrity):
    raise ValueError("PDF.js archive failed checksum verification")
with tarfile.open(pdf_archive) as archive:
    for name in ("pdf.min.mjs", "pdf.worker.min.mjs", "LICENSE"):
        path = (
            "package/LICENSE" if name == "LICENSE" else "package/legacy/build/" + name
        )
        (output / name).write_bytes(archive.extractfile(path).read())

for item in (
    source / "style.css",
    source / "app.js",
    pages / "demo.css",
    pages / "demo.js",
    ROOT / "examples/repair.pdf",
):
    copyfile(item, output / item.name)

with tempfile.TemporaryDirectory() as tmp:
    store.DB = Path(tmp) / "seed.db"
    store.init()
    store.seed()
    with store.tx() as conn:
        seeds = store.all_cases(conn)
    assert len(seeds) == 6
    dataset = {
        "gateway": endpoint,
        "seeds": seeds,
        "policies": POLICIES,
        "recording": json.loads(
            (ROOT / "docs/sample-ai-trace.json").read_text(encoding="utf-8")
        ),
    }
    (output / "sample.js").write_text(
        "window.demoData = " + json.dumps(dataset) + ";\n", encoding="utf-8"
    )

markup = (source / "index.html").read_text(encoding="utf-8")
logo = markup[markup.index("<svg") : markup.index("</svg")] + "</svg>"
(output / "icon.svg").write_text(
    logo.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"'), encoding="utf-8"
)
markup = markup.replace("</head>", '<link rel="icon" href="./icon.svg"></head>')
patches = {
    'href="/"': 'href="./"',
    'href="/static/style.css"': 'href="./style.css"',
    "</head>": """  <meta name="description" content="Try a fictional motor claim from first notice to a simulated payment. No account or installation required.">
    <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; worker-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'">
    <link rel="stylesheet" href="./demo.css">
  </head>""",
    "Local sandbox": "Browser demo",
    '<b class="avatar">DR</b>': '<a class="project" href="https://github.com/SouravJanbandhu/claimflow-automation" target="_blank" rel="noopener">GitHub ↗</a>',
    '<div id="stats"></div>': (pages / "guide.html").read_text(encoding="utf-8")
    + '<div id="stats"></div>',
    '<a href="/static/register.html">Finance register ↗</a>': '<button id="ledger">Finance register</button>',
    '<a href="/docs">API docs ↗</a>': '<a href="https://github.com/SouravJanbandhu/claimflow-automation/blob/main/docs/api.md" target="_blank" rel="noopener">API guide ↗</a>',
    '<script src="/static/app.js"></script>': """<dialog id="inspector" aria-labelledby="inspector-title"><div class="row"><h2 id="inspector-title"></h2><button id="dismiss" aria-label="Close details">×</button></div><div id="inspect-body"></div></dialog>
    <script src="./sample.js"></script>
    <script src="./demo.js"></script>
    <script src="./app.js"></script>""",
}
for old, new in patches.items():
    assert markup.count(old) == 1, old
    markup = markup.replace(old, new)
if endpoint:
    markup = markup.replace("connect-src 'self';", f"connect-src 'self' {endpoint};")
(output / "index.html").write_text(markup, encoding="utf-8")
print("Demo ready in", output)
