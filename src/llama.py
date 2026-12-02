import json
from urllib.request import ProxyHandler, Request, build_opener

def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated field in JSON from llama.cpp")
    return fields

class LlamaClient:
    def __init__(self, url):
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.client = build_opener(ProxyHandler({}))

    def complete(self, prompt, cards, schema, max_tokens):
        body = {
            "model": "qwen3-1.7b",
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(cards, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object", "schema": schema},
            "chat_template_kwargs": {"enable_thinking": False},
            "temperature": 0,
            "max_tokens": max_tokens,
            "stream": False,
        }
        
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = Request(self.url, data=data, headers={"Content-Type": "application/json"})
        
        with self.client.open(req, timeout=180) as res:
            choice = json.load(res)["choices"][0]

        if choice["finish_reason"] != "stop":
            raise ValueError("Incomplete response from llama.cpp")
        
        return json.loads(choice["message"]["content"], object_pairs_hook=unique_fields)
