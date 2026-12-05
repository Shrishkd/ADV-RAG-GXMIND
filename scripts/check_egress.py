import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


def write_proof(destination, xml_path, image_id, revision, model_volume):
    tests = ET.parse(xml_path).findall(".//testcase")
    if not tests or any(test.find(tag) is not None for test in tests
                        for tag in ("error", "failure", "skipped")):
        raise ValueError("The offline suite must pass with every test executed")
    live = next((test for test in tests if test.get("name") == "test_actual_offline_intake"), None)
    if live is None:
        raise ValueError("Missing live intake test")
    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        "# Offline verification result", "",
        f"The network-disabled Linux container passed all {len(tests)} tests on {finished}.",
        f"The real-model intake test completed in {live.get('time')} seconds. It checked historical "
        "SOP eligibility and verified the audit chain after processing the report.", "",
        "| Run setting | Observed value |", "|---|---|",
        f"| Source revision | `{revision}` |", f"| Local image ID | `{image_id}` |",
        "| Docker network | `none` |", "| Image pull policy | `never` |",
        "| Installation | Local wheels, package index disabled, required hashes |",
        f"| Model mount | `{model_volume or 'workspace models directory'}` |", "",
        "The result covers the staged Linux environment and the exercised request. "
        "Re-run the proof after changing a binary, model, dependency or configuration.", "",
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--docker",action="store_true")
    parser.add_argument("--model-volume",help="Docker volume containing the verified model directories and bin/")
    parser.add_argument("--report",type=Path,help="Write a verified Docker test receipt in Markdown")
    args = parser.parse_args()
    if args.report and not args.docker:
        parser.error("--report requires --docker")
    if args.docker:
        cmd = ["docker", "run", "--rm", "--pull=never", "--network", "none",
               "-v", f"{Path.cwd()}:/workspace"]
        if args.model_volume:
            cmd.extend(["-v", f"{args.model_volume}:/workspace/models:ro"])
        options = ["-w", "/workspace", "-e", "PYTHONPATH=src", "-e", "GXP_LIVE_TEST=1",
                    "-e", "GXP_LLAMA_SERVER=/workspace/models/bin/llama-server", "gxp-offline:py311",
                    "sh", "-ec", "python -m pip install --no-index --find-links wheels "
                    "--require-hashes -r requirements.lock.txt && python -m pytest tests"]
        if not shutil.which("docker"):
            print(subprocess.list2cmdline(cmd + options))
            if args.report:
                raise SystemExit("Docker is required to produce the proof")
            return
        if args.report:
            revision = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
            image_id = subprocess.check_output(["docker","image","inspect","gxp-offline:py311",
                                                "--format","{{.Id}}"],text=True).strip()
            options[options.index("gxp-offline:py311")] = image_id
            with tempfile.TemporaryDirectory() as temp:
                cmd.extend(["-v",f"{temp}:/proof"])
                options[-1] += " --junitxml=/proof/results.xml"
                subprocess.run(cmd + options,check=True)
                write_proof(args.report,Path(temp)/"results.xml",image_id,revision,args.model_volume)
            return
        cmd.extend(options)
    else:
        cmd = [sys.executable,"-m","pytest","tests"]
        os.environ["GXP_LIVE_TEST"] = "1"
    subprocess.run(cmd,check=True)


if __name__ == "__main__":
    main()
