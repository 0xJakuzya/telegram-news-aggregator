from .llama import LlamaClient
from .utils import root

summary_schema = {
    "type": "object",
    "properties": {"summary": {"type": "string", "minLength": 1, "maxLength": 450}},
    "required": ["summary"],
    "additionalProperties": False,
}

class Summarizer:
    def __init__(self, mongo, url):
        self.mongo = mongo
        self.llama = LlamaClient(url)
        self.prompt = (root / "config" / "summary_prompt.txt").read_text(encoding="utf-8").strip()

    def summarize(self, events):
        draft = []
        for event in events:
            refs = event["message_refs"][:3]
            messages = self.mongo.get_messages_by_keys([(ref["channel_id"], ref["id"]) for ref in refs], raw=True)
            sources = []
            for ref in refs:
                msg = messages.get((ref["channel_id"], ref["id"]), {})
                if text := (msg.get("message") or "").strip():
                    sources.append({**ref, "excerpt": text[:700]})
            
            if not sources:
                raise ValueError(f"No source text for event {event['_id']}")

            res = self.llama.complete(self.prompt, [source["excerpt"] for source in sources], summary_schema, 280)
            summary = res["summary"].strip()
            
            if not summary or len(summary) > 450:
                raise ValueError("Invalid summary length from llama.cpp")
            
            draft.append({"event_id": event["_id"], "summary": summary, "sources": sources})
        
        return draft
