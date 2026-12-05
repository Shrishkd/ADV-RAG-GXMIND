from gxp.registry import load_registry
from gxp.config import load_settings

if __name__ == "__main__":
    for name, entry in load_registry(load_settings().registry_path).items():
        print(name, entry["id"], entry["sha256"])
