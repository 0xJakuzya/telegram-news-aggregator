import os
from datetime import datetime
from hashlib import sha256
from pymongo import MongoClient, ReplaceOne
from dotenv import load_dotenv

load_dotenv()

class MongoDBClient:
    def __init__(self):
        self.uri = os.getenv("MONGO_ADDRESS")
        self.db_name = os.getenv("MONGO_DATABASE_NAME")
        self.client = MongoClient(self.uri)
        db = self.client[self.db_name]
        self.raw = db["raw_messages"]
        self.processed = db["processed_messages"]
        self.clusters = db["news_clusters"]
        self.selections = db["digest_selections"]
        self.drafts = db["digest_drafts"]
        self.create_indexes()

    def create_indexes(self):
        for collection in (self.raw, self.processed):
            collection.create_index([("id", 1), ("channel_id", 1)], unique=True, name="message_channel_unique")

    def save_raw_messages(self, messages):
        now = datetime.utcnow()
        count = 0
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            text = msg["message"]
            result = self.raw.update_one(
                key,
                {
                    "$setOnInsert": {
                        "id": msg["id"],
                        "channel_id": msg["channel_id"],
                        "created_at": now,
                    },
                    "$set": {
                        "message": text,
                        "views": msg.get("views"),
                        "date": msg.get("date"),
                        "channel_username": msg.get("channel_username"),
                        "is_processed": msg.get("is_processed", False),
                        "updated_at": now
                    }
                },
                upsert=True
            )
            count += 1 if result.upserted_id else 0
            digest = sha256(text.encode("utf-8")).hexdigest()
            self.processed.update_one({**key, "source_hash": {"$ne": digest}}, {"$set": {"is_processed": False}})
        return count

    def save_processed_messages(self, messages):
        now = datetime.utcnow()
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            if self.raw.find_one({**key, "message": msg["message"]}, {"_id": 1}):
                fields = {name: msg.get(name) for name in ("date", "views", "channel_username", "cleaned_text")}
                digest = sha256(msg["message"].encode("utf-8")).hexdigest()
                fields.update(source_hash=digest, is_processed=True, processed_at=now)
                self.processed.update_one(key, {"$set": fields, "$unset": {"message": ""}}, upsert=True)

    def get_messages(self):
        return list(self.processed.find({}))

    def get_messages_by_keys(self, keys, *, raw=False):
        if not keys:
            return {}
        query = {"$or": [{"channel_id": channel_id, "id": message_id} for channel_id, message_id in keys]}
        collection = self.raw if raw else self.processed
        return {(msg["channel_id"], msg["id"]): msg for msg in collection.find(query)}

    def iter_index_messages(self):
        ids = {"$type": ["int", "long"]}
        return self.processed.find({"id": ids, "channel_id": ids})

    def get_event_messages(self, start, end):
        query = {"date": {"$gte": start, "$lt": end}, "is_processed": {"$ne": False}}
        return self.processed.find(query).sort([("date", 1), ("channel_id", 1), ("id", 1)])

    def save_events(self, start, end, events):
        scope = {"window_start": start, "window_end": end}
        old_ids = {row["_id"] for row in self.clusters.find(scope, {"_id": 1})}
        ids = {event["_id"] for event in events}
        if events:
            self.clusters.bulk_write([ReplaceOne({"_id": event["_id"]}, event, upsert=True) for event in events])
        if stale := old_ids - ids:
            self.clusters.delete_many({**scope, "_id": {"$in": list(stale)}})

    def save_selection(self, start, end, events):
        self.selections.replace_one({"_id": start}, {"_id": start, "window_start": start, "window_end": end, "events": events}, upsert=True)

    def save_draft(self, start, end, events):
        self.drafts.replace_one({"_id": start}, {"_id": start, "window_start": start, "window_end": end, "events": events}, upsert=True)

    def close(self):
        self.client.close()
