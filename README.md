# Telegram news aggregator

An ML pipeline for Russian-language Telegram news that groups related posts into events and uses a local LLM to draft daily digests for manual review.

## Technologies

- Python and Telethon for Telegram data collection and text preprocessing.
- Sentence Transformers and ru-en-RoSBERTa for batch text embeddings.
- Qdrant for cosine similarity search over post embeddings. The pipeline uses these results to cluster related posts into events.
- llama.cpp and Qwen3 1.7B for local LLM inference, event ranking, and source-based summarization.
- MongoDB for original posts in raw_messages, cleaned text in processed_messages, and draft digests in digest_drafts.
- Docker Compose for local database services.

## installation

```bash
git clone https://github.com/0xJakuzya/sentiment-analysis-tg-news.git
cd sentiment-analysis-tg-news
python -m pip install -r requirements.txt
```

## setup

### 1. environment variables (.env)

create a `.env` file in the project root:

```env
# Telegram API (get credentials at my.telegram.org)
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash

# Session
SESSION_NAME=session
SESSION_DIR=sessions

# MongoDB
MONGO_ADDRESS=mongodb://localhost:27017
MONGO_DATABASE_NAME=telegram_sentiment

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION_NAME=news_messages

# Optional local LLM for ranking and summarization
# LLAMA_CPP_URL=http://127.0.0.1:8080
```

## running

### locally

```bash
docker compose up -d mongodb qdrant
python main.py
```

## project structure

```
sentiment-analysis-tg-news
├── config/
│   ├── channels.json      # channels to scrape
│   ├── pipeline.json      # message limit and embedding model
│   ├── preprocessing.json # text preprocessing rules
│   ├── prompt.txt         # event ranking prompt
│   └── summary_prompt.txt # summarization prompt
├── src/
│   ├── telegram_scraper.py # Telegram client
│   ├── preprocessing.py   # collection and text cleaning
│   ├── mongodb.py         # MongoDB storage
│   ├── embedder.py        # batch embedding and indexing
│   ├── qdrantdb.py        # vector collection and queries
│   ├── semantic_search.py # post lookup and similarity results
│   ├── event_clusterer.py # groups related posts
│   ├── event_ranker.py    # selects events for the digest
│   ├── summarizer.py      # drafts summaries from source posts
│   ├── llama.py           # llama.cpp client
│   └── utils.py           # configuration loading
├── sessions/              # saved Telethon sessions
├── main.py                # entry point
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```
