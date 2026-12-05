"""Inventory the installed distribution versions selected for this host by the lock."""
from importlib.metadata import distribution
import json
from pathlib import Path
import re

from packaging.requirements import Requirement
from gxp.registry import digest


def main():
    lines = ["# Offline assistant software inventory","","## Python environment","",
             "| Distribution | Installed version | Declared licence |","|---|---|---|"]
    for line in Path("requirements.lock.txt").read_text().splitlines():
        if not re.match(r"^[A-Za-z0-9_-]+==",line):
            continue
        req = Requirement(line.rstrip(" \\"))
        if req.marker and not req.marker.evaluate():
            continue
        dist = distribution(req.name)
        if dist.version not in req.specifier:
            raise ValueError(f"{req.name} differs from the lock: {dist.version}")
        meta = dist.metadata
        licence = meta.get("License-Expression") or next((x.split(" :: ")[-1] for x in meta.get_all("Classifier",[])
                   if x.startswith("License ::") and x.count(" :: ")>1),None) or meta.get("License","Unspecified")
        lines.append(f"| {req.name} | {dist.version} | {licence.splitlines()[0][:180]} |")
    lines += ["","## Pinned model artifacts","","| Source and revision | File | SHA-256 | Licence |","|---|---|---|"]
    for e in json.loads(Path("config/model_registry.yaml").read_text()).values():
        for name,checksum in e["files"].items():
            if digest(Path(e["path"])/name) != checksum:
                raise ValueError(f"Checksum mismatch: {name}")
            lines.append(f"| {e['id']} | {name} | {checksum} | {e['licence']} |")
    lines += ["","## Other runtime components","","- HTMX 2.0.4, Zero-Clause BSD. Vendored file SHA-256 "
              + digest(Path("src/gxp/api/static/htmx.min.js"))+".",
              "- llama.cpp b13004, MIT. Windows CPU x64 distribution archive SHA-256 "
              "`b77d931d78768aa0647e55a594d1fe3edb94f515d57c753e6e7e7c7d85820b94`."]
    Path("SBOM.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
