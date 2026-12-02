import json
from operator import itemgetter
from urllib.request import ProxyHandler, Request, build_opener
from .utils import root

score_schema = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 3},
        "reason": {"type": "string", "minLength": 1, "maxLength": 140},
    },
    "required": ["score", "reason"],
    "additionalProperties": False,
}

def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated field in scores from llama.cpp")
    return fields

class EventRanker:
    def __init__(self, url):
        self.url = url.rstrip("/") + "/v1/chat/completions"
        self.client = build_opener(ProxyHandler({}))
        self.prompt = (root / "config" / "prompt.txt").read_text(encoding="utf-8").strip()

    def rank(self, events):
        ranked = []
        for i in range(0, len(events), 8):
            batch = events[i:i + 8]
            for event, result in zip(batch, self.score_batch(batch), strict=True):
                if result["score"] >= 2:
                    ranked.append((result["score"], event["last_seen"], event["_id"], result["reason"]))
        ranked.sort(key=itemgetter(2))
        ranked.sort(key=itemgetter(0, 1), reverse=True)
        return [{"event_id": event_id, "score": score, "reason": reason} for score, _, event_id, reason in ranked[:10]]

    def score_batch(self, events):
        cards = []
        for i, event in enumerate(events, 1):
            channels = {ref["channel_id"] for ref in event["message_refs"]}
            cards.append({
                "id": i,
                "text": event["representative_text"][:300],
                "sources": len(channels),
            })

        ids = [str(i) for i in range(1, len(cards) + 1)]

        scores_schema = {
            "type": "object",
            "properties": dict.fromkeys(ids, score_schema),
            "required": ids,
            "additionalProperties": False,
        }

        schema = {
            "type": "object",
            "properties": {"scores": scores_schema},
            "required": ["scores"],
            "additionalProperties": False,
        }

        body = {
            "model": "qwen3-1.7b",
            "messages": [
                {"role": "system", "content": self.prompt},
                {"role": "user", "content": json.dumps(cards, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object", "schema": schema},
            "chat_template_kwargs": {"enable_thinking": False},
            "temperature": 0,
            "max_tokens": 640,
            "stream": False,
        }

        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = Request(self.url, data=data, headers={"Content-Type": "application/json"})

        with self.client.open(req, timeout=180) as res:
            choice = json.load(res)["choices"][0]

        if choice["finish_reason"] != "stop":
            raise ValueError("Incomplete event scores from llama.cpp")

        scores = json.loads(choice["message"]["content"], object_pairs_hook=unique_fields)["scores"]

        if not isinstance(scores, dict) or scores.keys() != set(ids):
            raise ValueError("Missing or unexpected event IDs from llama.cpp")

        results = []
        for idx in ids:
            score, reason = scores[idx]["score"], scores[idx]["reason"]

            if type(score) is not int or not 0 <= score <= 3:
                raise ValueError("Invalid score from llama.cpp")

            if not isinstance(reason, str) or len(reason) > 140 or not reason.strip():
                raise ValueError("Invalid reason from llama.cpp")

            results.append({"score": score, "reason": reason.strip()})

        return results
