"""Stage the pinned CPU inference executable and its native dependencies while online."""
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from gxp.registry import digest, verify_server


def main():
    spec = json.loads(Path("config/llama_runtime.json").read_text())[sys.platform]
    root = Path("models/bin-win" if os.name=="nt" else "models/bin")
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work)/spec["archive"]
        url = f"https://github.com/ggml-org/llama.cpp/releases/download/{spec['release']}/{archive.name}"
        with urllib.request.urlopen(url,timeout=120) as src, archive.open("wb") as dest:
            shutil.copyfileobj(src,dest)
        if digest(archive)!=spec["archive_sha256"]:
            raise ValueError("Inference archive checksum mismatch")
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as bundle:
                for name in spec["files"]:
                    member, = [s for s in bundle.namelist() if Path(s).name==name]
                    with bundle.open(member) as src,(root/name).open("wb") as dest:
                        shutil.copyfileobj(src,dest)
        else:
            with tarfile.open(archive) as bundle:
                for name in spec["files"]:
                    member, = [s for s in bundle.getmembers() if Path(s.name).name==name]
                    with bundle.extractfile(member) as src,(root/name).open("wb") as dest:
                        shutil.copyfileobj(src,dest)
        (root/spec["executable"]).chmod(0o755)
        verify_server(root/spec["executable"])


if __name__=="__main__":
    main()
