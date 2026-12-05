from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from gxp.api.app import app, token
from gxp.db.session import session
from gxp.review import provision
from gxp.seed import seed


def test_intake_requires_identity_and_form_token(tmp_path,monkeypatch):
    path = tmp_path/"desk.sqlite3"
    seed(Path("data"),path)
    with session(path) as db:
        uid = provision(db,"engineer","test-passphrase","investigator",[])
    monkeypatch.setattr(app.state,"services",SimpleNamespace(settings=SimpleNamespace(database_path=path)),raising=False)
    client = TestClient(app)
    assert client.get("/").status_code==401
    auth = ("engineer","test-passphrase")
    assert "Deviation intake" in client.get("/",auth=auth).text
    assert client.get("/audit",auth=auth).status_code==403
    assert client.post("/intake",data={"csrf":"wrong","report":"x"},auth=auth).status_code==403
    assert token((uid,"engineer")) in client.get("/",auth=auth).text
