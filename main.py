import asyncio
import os
from contextlib import closing
from datetime import datetime, timedelta, timezone
from src.embedder import Embedder
from src.event_clusterer import EventClusterer
from src.event_ranker import EventRanker
from src.preprocessing import MessageCollector
from src.qdrantdb import Qdrant
from src.summarizer import Summarizer

def main():
    with closing(MessageCollector()) as collector:
        asyncio.run(collector.run())
        with closing(Qdrant()) as qdrant:
            Embedder(collector.mongo, qdrant).process_messages()
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            end = today + timedelta(days=1)
            events = EventClusterer(collector.mongo, qdrant).build(today, end)
        if url := os.getenv("LLAMA_CPP_URL"):
            selection = EventRanker(url).rank(events)
            collector.mongo.save_selection(today, end, selection)
            by_id = {event["_id"]: event for event in events}
            draft = Summarizer(collector.mongo, url).summarize([by_id[item["event_id"]] for item in selection])
            collector.mongo.save_draft(today, end, draft)

if __name__ == "__main__":
    main()
