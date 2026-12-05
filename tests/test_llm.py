import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from pydantic import BaseModel
from gxp.llm import LlamaClient


class Answer(BaseModel):
    value: int


def test_schema_retry_uses_loopback_and_records_provenance():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            content = '{}' if len(requests) == 1 else '{"value": 4}'
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices":[{"message":{"content":content}}]}).encode())

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = LlamaClient(dict(id="test",sha256="a"*64), server.server_port, 42, 4096)
        result, trace = client.generate(dict(id="p",sha256="b"*64,text="Return an integer"), {}, Answer)
        assert result.value == 4 and trace["prompt_sha256"] == "b"*64
        assert len(requests) == 2
        assert requests[0]["temperature"] == 0 and requests[0]["response_format"]["type"] == "json_schema"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
