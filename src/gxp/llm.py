import json
from http.client import HTTPConnection

from pydantic import ValidationError


class LlamaClient:
    def __init__(self, model, port, seed, context_length):
        self.model = model
        self.port = port
        self.key = None
        self.params = dict(temperature=0, top_p=1, seed=seed, context_length=context_length)

    def generate(self, prompt, data, schema):
        messages = [{"role": "system", "content": prompt["text"]},
                    {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]
        request = dict(model=self.model["id"], messages=messages, temperature=0, top_p=1, seed=self.params["seed"],
                       max_tokens=512, stream=False, response_format={"type":"json_schema","json_schema":{
                       "name":schema.__name__, "strict":True, "schema":schema.model_json_schema()}})
        for attempt in range(2):
            connection = HTTPConnection("127.0.0.1", self.port, timeout=1800)
            try:
                connection.request("POST", "/v1/chat/completions", json.dumps(request),
                                   {"Content-Type":"application/json", **(
                                       {"Authorization":"Bearer "+self.key} if self.key else {})})
                response = connection.getresponse()
                raw = response.read().decode()
                if response.status != 200:
                    raise RuntimeError(f"Local inference returned HTTP {response.status}: {raw[:300]}")
            finally:
                connection.close()
            text = json.loads(raw)["choices"][0]["message"]["content"]
            try:
                result = schema.model_validate_json(text)
            except ValidationError:
                if attempt:
                    raise
                messages.append({"role":"user","content":"Return a value satisfying every schema constraint."})
                continue
            return result, dict(raw=raw, model_id=self.model["id"], model_sha256=self.model["sha256"],
                                prompt_id=prompt["id"], prompt_sha256=prompt["sha256"], parameters=self.params)
