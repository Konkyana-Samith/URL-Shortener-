# Snip — URL Shortener

A URL shortener built with **FastAPI**, **SQLite**, and **Jinja2**. No JavaScript. No Docker. Just clean Python.

---

## Features

- Shorten any URL to a 6-character code
- Custom aliases (e.g. `/my-blog` instead of `/aB3x9Z`)
- Link expiry — set how many days a link stays active
- Click tracking — counts every redirect
- Analytics page — see all links, clicks, and expiry status

---

## Tech Stack

| Layer | Tool |
|---|---|
| Backend | FastAPI (Python) |
| Database | SQLite via SQLAlchemy |
| Frontend | HTML + CSS via Jinja2 (no JS) |
| Server | Uvicorn |

---

## Project Structure

```
├── app/
│   ├── main.py        ← All routes
│   ├── models.py      ← Database table definition
│   ├── database.py    ← SQLite connection
│   ├── schemas.py     ← Input validation (Pydantic)
│   └── utils.py       ← Base62 short code generation
├── templates/
│   ├── index.html     ← Home page
│   └── analytics.html ← Stats page
├── static/
│   └── style.css
└── requirements.txt
```

---

## Running Locally

```bash
git clone https://github.com/Konkyana-Samith/URL-Shortener-.git
cd URL-Shortener-

python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in your browser.

---

## Key Design Decisions

**Why SQLite?**
Zero configuration, single file. Fine for this scale. Switching to PostgreSQL only requires changing one line — the `DATABASE_URL` in `database.py`.

**Why 302 instead of 301?**
301 is cached by browsers — clicks stop reaching the server, breaking the counter. 302 hits the server every time, keeping counts accurate.

**Why Base62 over MD5?**
MD5 hex truncation gives 16⁶ ≈ 16 million codes. Base62 gives 62⁶ ≈ 56 billion — at the same 6-character length.

**Why check expiry on redirect, not a background job?**
Simpler. On every redirect, if `expires_at < now` → return 410 Gone. Expired rows stay in the DB but take negligible space at this scale.
