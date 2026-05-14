# Snip — URL Shortener

A full-stack URL shortener built with **FastAPI**, **SQLite**, and **Jinja2** templates. No JavaScript. No Docker. No deployment complexity — just clean Python.

![Home Page](./docs/home.png)
![Analytics](./docs/analytics.png)

---

## Features

| Feature | Implementation |
|---|---|
| **URL shortening** | Base62 encoding of a random integer → 6-char short code |
| **Custom aliases** | User-defined short codes with alphanumeric validation |
| **Link expiry** | Optional `expires_at` datetime, checked on every redirect |
| **Click tracking** | Integer counter incremented atomically on each redirect |
| **Analytics page** | HTML table with click counts, creation date, and expiry status |
| **301 vs 302** | Uses 302 (temporary) to keep click counts accurate |

---

## Tech Stack

```
Backend:   FastAPI (Python)
Database:  SQLite via SQLAlchemy ORM
Frontend:  HTML + CSS via Jinja2 templates (zero JavaScript)
Server:    Uvicorn (ASGI)
```

**Why this stack?**
- **FastAPI** — automatic request validation via Pydantic, great docs at `/docs`
- **SQLite** — zero-config, single-file database. Sufficient for this scale.
- **SQLAlchemy** — ORM means switching to PostgreSQL later requires only changing `DATABASE_URL`
- **No JavaScript** — all interactivity is pure HTML forms; keeps the project fully explainable

---

## Project Structure

```
URL_Shortener/
├── app/
│   ├── main.py        ← FastAPI routes (home, shorten, redirect, analytics)
│   ├── models.py      ← SQLAlchemy ORM model (the `urls` table)
│   ├── database.py    ← SQLite connection + session factory
│   ├── schemas.py     ← Pydantic validation schemas
│   └── utils.py       ← Base62 encoding logic
├── templates/
│   ├── index.html     ← Home page (shorten form + result display)
│   └── analytics.html ← Stats page (link table + summary cards)
├── static/
│   └── style.css      ← Dark-mode design system (no framework)
├── requirements.txt
└── README.md
```

---

## Running Locally

```bash
# 1. Clone and enter the project
git clone https://github.com/your-username/url-shortener.git
cd url-shortener

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate  # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the server
uvicorn app.main:app --reload

# 5. Open in browser
# http://127.0.0.1:8000
```

The SQLite database file (`url_shortener.db`) is created automatically on first run.

---

## API Routes

| Method | Route | Description |
|---|---|---|
| `GET` | `/` | Home page with the shorten form |
| `POST` | `/shorten` | Create a new short URL (form submission) |
| `GET` | `/{short_code}` | Redirect to the original URL (302) |
| `GET` | `/analytics` | Stats page for all links |

FastAPI also auto-generates interactive API docs at:
- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

---

## Database Schema

```sql
CREATE TABLE urls (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    original_url TEXT    NOT NULL,
    short_code  TEXT    NOT NULL UNIQUE,
    clicks      INTEGER NOT NULL DEFAULT 0,
    created_at  DATETIME NOT NULL,
    expires_at  DATETIME          -- NULL means never expires
);
```

**Design decisions:**
- `short_code` has a `UNIQUE` index — fast O(log n) lookups + duplicate prevention at the DB level
- `expires_at` is `NULL`-able — no separate "never-expiring" boolean needed
- No `updated_at` — links are immutable after creation

---

## How Base62 Encoding Works

```python
ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
# 62 characters → 62^6 = ~56 billion possible 6-character codes

def encode_base62(number):
    digits = []
    while number > 0:
        digits.append(ALPHABET[number % 62])
        number //= 62
    return "".join(reversed(digits))
```

**Why not MD5 truncation?**  
MD5 produces hex digits (0–9, a–f = 16 chars). Taking 6 hex chars = 16⁶ ≈ 16 million codes.  
Base62 gives 62⁶ ≈ **56 billion codes** — 3,500× more space at the same URL length.

---

## Design Decisions & Trade-offs

### Why SQLite instead of PostgreSQL?
SQLite stores everything in a single file — zero configuration. The write bottleneck is concurrent writes: SQLite locks the file per write transaction. For a portfolio project or low-traffic service, this is irrelevant. **Migration path**: change `DATABASE_URL` in `database.py` from `sqlite:///./url_shortener.db` to `postgresql://user:pass@host/db` — no other code changes required.

### Why 302 instead of 301?
- **301 (Permanent)**: browsers cache the redirect. Future clicks skip the server entirely. Bad for us: click counts stop updating, and we can't expire links for cached users.
- **302 (Temporary)**: every click hits the server. We get accurate counts and can expire/update links. Correct choice for a URL shortener where we control the destination.

### Why check expiry on redirect instead of a background job?
A background job (e.g., a cron that deletes expired rows) adds operational complexity. Our approach: check `expires_at < now()` on every redirect. If expired → return `410 Gone`. Trade-off: expired rows stay in the DB, consuming a trivial amount of space. Acceptable at this scale.

### Why Pydantic for validation?
FastAPI integrates Pydantic natively. When a form is submitted, Pydantic validates:
- `original_url` is a valid HTTP/HTTPS URL
- `custom_alias` contains only alphanumeric characters and hyphens
- `expires_in_days` is a positive integer

Invalid data gets a clear error message before any DB write happens. This is "fail fast" design.

---

## What I'd Change at Scale

| Current | At Scale |
|---|---|
| SQLite | PostgreSQL (concurrent writes, connection pooling) |
| `clicks += 1` on every request | Batch counter updates or Redis INCR |
| Expiry checked on redirect | Redis TTL + periodic DB cleanup job |
| Single server | Load balancer + multiple Uvicorn workers |
| No auth | API keys for programmatic access |

---

## Requirements

```
fastapi>=0.111.0
uvicorn[standard]>=0.29.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
jinja2>=3.1.0
python-multipart>=0.0.9
```

`python-multipart` is required for FastAPI to parse HTML form submissions (`Content-Type: application/x-www-form-urlencoded`).
