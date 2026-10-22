"""Collect installed production dependency licenses into the served build."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
web = root / "web"
lock = json.loads((web / "package-lock.json").read_text())
parts = ["Math Notebook: third-party production dependency license notices\n"]
for relative, metadata in sorted(lock["packages"].items()):
    if not relative or metadata.get("dev"):
        continue
    directory = web / relative
    if not (directory / "package.json").is_file() and metadata.get("optional"):
        continue
    package = json.loads((directory / "package.json").read_text())
    parts.append(
        f"\n{'=' * 72}\n{package['name']} {package['version']}\nLicense: {package.get('license', 'see package')}\n"
    )
    candidates = [
        p
        for p in directory.iterdir()
        if p.is_file()
        and (p.name.lower().startswith(("license", "licence", "copying", "notice")))
    ]
    for path in sorted(candidates):
        parts.append(path.read_text(encoding="utf-8", errors="replace"))
(web / "public").mkdir(exist_ok=True)
(web / "public" / "third-party-notices.txt").write_text(
    "\n".join(parts), encoding="utf-8"
)
print("Collected production dependency notices")
