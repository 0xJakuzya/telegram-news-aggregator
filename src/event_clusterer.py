from datetime import timezone
from .embedder import embedding_payload, point_id
from .semantic_search import SemanticSearch, message_link

class EventClusterer:
    def __init__(self, mongo, qdrant, min_score=0.85):
        self.mongo = mongo
        self.search = SemanticSearch(mongo, qdrant)
        self.min_score = min_score

    def build(self, start, end):
        if start.utcoffset() is None or end.utcoffset() is None or start >= end:
            raise ValueError("Expected an increasing interval with timezone-aware bounds")
        start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        messages = {}
        for msg in self.mongo.get_event_messages(start, end):
            if embedding_payload(msg, self.search.version) is not None:
                messages[msg["channel_id"], msg["id"]] = msg

        neighbors = {key: set() for key in messages}
        for key in messages:
            for hit in self.search.search(*key):
                other = (hit["channel_id"], hit["message_id"])
                if other != key and other in messages and hit["score"] >= self.min_score:
                    neighbors[key].add(other)
                    neighbors[other].add(key)

        events = []
        assigned = set()
        for seed, msg in messages.items():
            if seed in assigned:
                continue
            members = [seed]
            assigned.add(seed)
            for candidate in sorted(neighbors[seed] - assigned, key=lambda key: (messages[key]["date"], key)):
                if all(member in neighbors[candidate] for member in members):
                    members.append(candidate)
                    assigned.add(candidate)
                    
            events.append({
                "_id": f"{start.isoformat()}/{end.isoformat()}/{point_id(*seed)}",
                "window_start": start,
                "window_end": end,
                "message_refs": [
                    {"channel_id": channel, "id": post, "link": message_link(messages[channel, post])}
                    for channel, post in members
                ],
                "representative_text": msg["message"],
                "first_seen": msg["date"],
                "last_seen": messages[members[-1]]["date"],
            })
        self.mongo.save_events(start, end, events)
        return events
