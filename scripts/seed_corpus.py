"""Generate or import the phase 3 training corpus from the repository root."""

import argparse
from pathlib import Path

from gxp.config import load_settings
from gxp.seed import seed, write_sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--generate-only", action="store_true", help="Reproduce the published fixture files")
    args = parser.parse_args()
    if args.generate_only:
        write_sources(args.data_dir)
    else:
        added, historical = seed(args.data_dir, load_settings().database_path)
        print(f"Added {added} SOP versions and {historical} historical deviations.")


if __name__ == "__main__":
    main()
