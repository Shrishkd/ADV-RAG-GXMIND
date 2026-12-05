import os
from datetime import date
from pathlib import Path
import secrets
import socket

import pytest
from gxp.audit import verify_chain
from gxp.config import load_settings
from gxp.db.session import session
from gxp.investigate import investigate
from gxp.offline import loopback_only
from gxp.review import provision
from gxp.runtime import runtime
from gxp.seed import seed


@pytest.fixture
def egress_guard():
    with loopback_only():
        yield


def test_both_socket_entrypoints_block_external(egress_guard):
    with socket.socket() as sock:
        for method in (sock.connect,sock.connect_ex):
            with pytest.raises(AssertionError):
                method(("192.0.2.1",80))


@pytest.mark.skipif(os.environ.get("GXP_LIVE_TEST")!="1",reason="requires staged weights and llama-server")
def test_actual_offline_intake(tmp_path,egress_guard):
    settings = load_settings()
    settings.database_path = tmp_path/"live.sqlite3"
    seed(Path("data"),settings.database_path)
    with session(settings.database_path) as db:
        uid = provision(db,"offline-test",secrets.token_hex(16),"investigator",["SOP-QA-004"])
    with runtime(settings) as s, session(settings.database_path) as db:
        record, _, evidence = investigate(db,uid,"On 2025-03-31 the notification of a deviation was delayed. "
            "How soon should the quality desk be notified?",date(2025,3,31),s.client,s.search,s.prompts,s.thresholds)
        assert record and evidence["hits"] and all(h["version_label"]=="01" for h in evidence["hits"])
        assert verify_chain(db) is None
