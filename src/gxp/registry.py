import hashlib
import json
from pathlib import Path

from gxp.audit import append_event


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_registry(path=Path("config/model_registry.yaml")):
    entries = json.loads(path.read_text("utf-8"))
    for entry in entries.values():
        root = Path(entry["path"])
        actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if actual != set(entry["files"]):
            raise ValueError(f"Staged file set differs for {root}")
        for name, expected in entry["files"].items():
            if digest(root / name) != expected:
                raise ValueError(f"Model checksum mismatch: {name}")
        weight = next(name for name in actual if name.endswith((".gguf", ".safetensors")))
        entry.update(weight=str(root / weight), sha256=entry["files"][weight])
    return entries


def register(db, entries, prompt_root=Path("prompts")):
    prompts = {}
    for name in ("extraction", "triage", "narrative"):
        path = prompt_root / name / "v1.md"
        prompts[name] = dict(id=f"{name}/v1", path=str(path), sha256=digest(path), text=path.read_text("utf-8"))
    for kind, items in (("model", entries), ("prompt", prompts)):
        table = kind + "_registry"
        for item in items.values():
            record = (item["id"], item["path"], item["sha256"])
            old = db.execute(f"SELECT path,sha256 FROM {table} WHERE {kind}_id=?", (item["id"],)).fetchone()
            if old and old != record[1:]:
                raise ValueError(f"Immutable registry entry changed: {item['id']}")
            if not old:
                if kind == "model":
                    db.execute("INSERT INTO model_registry VALUES (?,?,?,?)", (*record, item["licence"]))
                else:
                    db.execute("INSERT INTO prompt_registry VALUES (?,?,?)", record)
                append_event(db, actor="startup", event_type=f"{kind}_version_registered", entity_type=kind,
                             entity_id=item["id"], payload={"sha256": item["sha256"]})
    return prompts
