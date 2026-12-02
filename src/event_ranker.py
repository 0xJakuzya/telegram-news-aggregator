from operator import itemgetter
from .llama import LlamaClient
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

class EventRanker:
    def __init__(self, url):
        self.llama = LlamaClient(url)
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

        scores = self.llama.complete(self.prompt, cards, schema, 640)["scores"]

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
