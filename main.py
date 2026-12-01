import asyncio
from contextlib import closing
from datetime import datetime, timedelta, timezone
from src.embedder import Embedder
from src.event_clusterer import EventClusterer
from src.inference import Inference
from src.qdrantdb import Qdrant

def main():
    with closing(Inference()) as pipeline:
        asyncio.run(pipeline.run())
        with closing(Qdrant()) as qdrant:
            Embedder(pipeline.mongo, qdrant).process_messages()
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            EventClusterer(pipeline.mongo, qdrant).build(today, today + timedelta(days=1))

if __name__ == "__main__":
    main()
