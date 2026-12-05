"""Online staging utility. The application never invokes this script."""
import json
import shutil
import urllib.request
from pathlib import Path
from gxp.registry import digest, load_registry

if __name__ == "__main__":
    for entry in json.loads(Path("config/model_registry.yaml").read_text()).values():
        for name, expected in entry["files"].items():
            target = Path(entry["path"]) / name
            if target.exists() and digest(target) == expected:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_suffix(target.suffix + ".part")
            url = f"https://huggingface.co/{entry['source']}/resolve/{entry['revision']}/{name}"
            with urllib.request.urlopen(url, timeout=120) as response, temp.open("wb") as out:
                shutil.copyfileobj(response, out)
            if digest(temp) != expected:
                raise ValueError(f"Downloaded checksum mismatch: {target}")
            temp.replace(target)
    load_registry()
