# Litterae AI Service

AI-powered palaeography transcription microservice built with **FastAPI** and **Claude AI (Anthropic)**. Designed for historical manuscript analysis with structured, line-by-line transcription and confidence scoring.

---

## Features

- `POST /api/v1/transcribe` – Upload a manuscript image and receive a faithful, scholarly transcription
- `GET /health` – Health check endpoint for load balancers and monitoring
- Preserves original spelling, punctuation, and abbreviations (no modernisation)
- Marks unclear words as `[unclear: option1/option2]`
- Returns structured JSON: `full_text`, `segments` (with confidence scores), and `metadata`
- Supports JPEG, PNG, TIFF, and WebP images (up to 20 MB)
- CORS pre-configured for React frontend on `localhost:3000` / `localhost:5173`

---

## Project Structure

```
litterae_ai/
├── main.py                  # FastAPI app, CORS, health check, lifespan
├── config.py                # Environment settings (Pydantic Settings)
├── routes/
│   └── transcribe.py        # POST /api/v1/transcribe endpoint
├── services/
│   ├── transcription.py     # Claude AI integration & response parsing
│   └── image_processor.py   # Image validation & preprocessing (Pillow)
├── models/
│   ├── request.py           # TranscriptionContext request model
│   └── response.py          # TranscribeResponse, Segment, Metadata models
└── utils/
    └── errors.py            # Custom HTTP exceptions
```

---

## Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/account/keys)

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/Piero-GM/litterae-ai-service.git
cd litterae-ai-service
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and set at minimum:

```env
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

### 5. Run the development server

```bash
uvicorn litterae_ai.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

---

## API Reference

### `GET /health`

Returns the service health status.

```json
{
  "status": "ok",
  "service": "Litterae AI Service",
  "version": "1.0.0"
}
```

---

### `POST /api/v1/transcribe`

Transcribes a manuscript image.

**Request** – `multipart/form-data`

| Field     | Type   | Required | Description                                            |
|-----------|--------|----------|--------------------------------------------------------|
| `image`   | file   | ✅        | Image file (JPEG, PNG, TIFF, WebP; max 20 MB)          |
| `context` | string | ❌        | Optional JSON: `{"language":"Latin","dateEstimate":"13th century","region":"France"}` |

**cURL example**

```bash
curl -X POST http://localhost:8000/api/v1/transcribe \
  -F "image=@manuscript.jpg" \
  -F 'context={"language":"Latin","dateEstimate":"13th century","region":"Northern France"}'
```

**Response** – `200 OK`

```json
{
  "full_text": "In nomine Domini nostri...\nAmen.",
  "segments": [
    {
      "line_number": 1,
      "text": "In nomine Domini nostri...",
      "confidence": 0.95,
      "notes": null
    },
    {
      "line_number": 2,
      "text": "Amen.",
      "confidence": 0.99,
      "notes": null
    }
  ],
  "metadata": {
    "processing_time_ms": 3421,
    "language_detected": "Latin",
    "estimated_accuracy": 0.93,
    "model_used": "claude-3-5-sonnet-20241022",
    "image_dimensions": "1024x768"
  }
}
```

**Error responses**

| Status | Meaning                                         |
|--------|-------------------------------------------------|
| 400    | Invalid image type, dimensions, or context JSON |
| 413    | File exceeds the 20 MB size limit               |
| 503    | Claude AI service unavailable / rate limited    |
| 500    | Unexpected internal error                       |

---

## Configuration Reference

All settings are read from environment variables (or `.env`):

| Variable           | Default                              | Description                              |
|--------------------|--------------------------------------|------------------------------------------|
| `ANTHROPIC_API_KEY`| —                                    | **Required.** Your Anthropic API key.    |
| `CLAUDE_MODEL`     | `claude-3-5-sonnet-20241022`         | Claude model identifier.                 |
| `CORS_ORIGINS`     | `http://localhost:3000,...`          | Comma-separated allowed CORS origins.    |
| `MAX_FILE_SIZE_MB` | `20`                                 | Maximum upload size in megabytes.        |
| `MAX_IMAGE_WIDTH`  | `10000`                              | Maximum image width in pixels.           |
| `MAX_IMAGE_HEIGHT` | `10000`                              | Maximum image height in pixels.          |
| `DEBUG`            | `false`                              | Enable verbose logging.                  |

---

## Production Deployment

For production use [Gunicorn](https://gunicorn.org/) with the Uvicorn worker class:

```bash
gunicorn litterae_ai.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers 4 \
  --bind 0.0.0.0:8000
```

Or use the provided `uvicorn` directly if deploying in a container:

```dockerfile
CMD ["uvicorn", "litterae_ai.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## License

[MIT](LICENSE)
