import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker",action="store_true")
    parser.add_argument("--model-volume",help="Docker volume containing the verified model directories and bin/")
    args = parser.parse_args()
    if args.docker:
        cmd = ["docker", "run", "--rm", "--pull=never", "--network", "none",
               "-v", f"{Path.cwd()}:/workspace"]
        if args.model_volume:
            cmd.extend(["-v", f"{args.model_volume}:/workspace/models:ro"])
        cmd.extend(["-w", "/workspace", "-e", "PYTHONPATH=src", "-e", "GXP_LIVE_TEST=1",
                    "-e", "GXP_LLAMA_SERVER=/workspace/models/bin/llama-server", "gxp-offline:py311",
                    "sh", "-ec", "python -m pip install --no-index --find-links wheels "
                    "--require-hashes -r requirements.lock.txt && python -m pytest tests"])
        if not shutil.which("docker"):
            print(subprocess.list2cmdline(cmd))
            return
    else:
        cmd = [sys.executable,"-m","pytest","tests"]
        os.environ["GXP_LIVE_TEST"] = "1"
    subprocess.run(cmd,check=True)


if __name__ == "__main__":
    main()
