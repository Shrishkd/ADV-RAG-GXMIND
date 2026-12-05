from gxp.registry import load_registry

if __name__ == "__main__":
    for name, entry in load_registry().items():
        print(name, entry["id"], entry["sha256"])
