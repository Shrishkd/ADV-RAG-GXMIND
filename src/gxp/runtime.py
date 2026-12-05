import hashlib
import json
import secrets
import os
import socket
import subprocess
import time
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace

from gxp.audit import append_event
from gxp.config import Thresholds, load_settings
from gxp.db.session import session
from gxp.db.migrations import migrate
from gxp.llm import LlamaClient
from gxp.registry import load_registry, register, verify_server
from gxp.retrieval import LocalSearch


@contextmanager
def runtime(settings=None):
    settings = settings or load_settings()
    import torch
    torch.set_num_threads(settings.threads)
    entries = load_registry(settings.registry_path)
    executable = verify_server(settings.llama_server)
    thresholds = Thresholds.load(settings.thresholds_path)
    migrate(settings.database_path)
    with session(settings.database_path) as db:
        prompts = register(db, entries)
        config = dict(thresholds=thresholds, seed=settings.seed,context_length=settings.context_length)
        fingerprint = hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
        last = db.execute("SELECT entity_id FROM audit_event WHERE event_type='configuration_loaded' "
                          "ORDER BY seq DESC LIMIT 1").fetchone()
        if last != (fingerprint,):
            append_event(db,actor="startup",event_type="configuration_loaded",entity_type="configuration",
                         entity_id=fingerprint,payload=config)
    search = LocalSearch(Path(entries["embedder"]["path"]),Path(entries["reranker"]["path"]),entries["embedder"]["id"])
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    model = entries["llm"]
    key = secrets.token_hex(32)
    process = subprocess.Popen([str(executable),"--model",model["weight"],"--alias",model["id"],
        "--host","127.0.0.1","--port",str(port),"--ctx-size",str(settings.context_length),
        "--parallel","1","--threads",str(settings.threads),"--n-gpu-layers","0","--offline","--no-webui",
        "--batch-size","256","--ubatch-size","128",
        *(["--mlock"] if os.environ.get("GXP_LOCK_WEIGHTS") == "1" else []),
        "--api-key",key],stdout=subprocess.DEVNULL)
    try:
        deadline = time.monotonic()+180
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"llama-server exited with code {process.returncode}")
            connection = HTTPConnection("127.0.0.1",port,timeout=2)
            try:
                connection.request("GET","/health",headers={"Authorization":"Bearer "+key})
                if connection.getresponse().status == 200:
                    break
            except OSError:
                pass
            finally:
                connection.close()
            time.sleep(.25)
        else:
            raise TimeoutError("Local inference server did not become ready")
        client = LlamaClient(model,port,settings.seed,settings.context_length)
        client.key = key
        yield SimpleNamespace(client=client,search=search,prompts=prompts,thresholds=thresholds,
                              entries=entries,settings=settings)
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=30)
