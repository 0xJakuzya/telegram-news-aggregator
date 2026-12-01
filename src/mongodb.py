import os
from datetime import datetime
from pymongo import MongoClient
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
        self.create_indexes()

    def create_indexes(self):
        for collection in (self.raw, self.processed):
            collection.create_index([("id", 1), ("channel_id", 1)], unique=True, name="message_channel_unique")

    def save_raw_messages(self, messages):
        now = datetime.utcnow()
        count = 0
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            result = self.raw.update_one(
                key,
                {
                    "$setOnInsert": {
                        "id": msg["id"],
                        "channel_id": msg["channel_id"],
                        "created_at": now,
                    },
                    "$set": {
                        "message": msg.get("message"),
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
            self.processed.update_one({**key, "message": {"$ne": msg.get("message")}}, {"$set": {"is_processed": False}})
        return count

    def save_processed_messages(self, messages):
        now = datetime.utcnow()
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            if self.raw.find_one({**key, "message": msg["message"]}, {"_id": 1}):
                fields = {name: msg.get(name) for name in ("message", "date", "views", "channel_username", "cleaned_text")}
                fields.update(is_processed=True, processed_at=now)
                self.processed.update_one(key, {"$set": fields}, upsert=True)

    def get_messages(self):
        return list(self.processed.find({}))

    def get_messages_by_keys(self, keys):
        if not keys:
            return {}
        query = {"$or": [{"channel_id": channel_id, "id": message_id} for channel_id, message_id in keys]}
        return {(msg["channel_id"], msg["id"]): msg for msg in self.processed.find(query)}

    def iter_index_messages(self):
        ids = {"$type": ["int", "long"]}
        return self.processed.find({"id": ids, "channel_id": ids})

    def close(self):
        self.client.close()
