"""
main.py — FastAPI application: all routes and startup logic

Route map:
  GET  /                        → Home page (shorten form)
  POST /shorten                 → Create a short URL (form submission)
  GET  /{short_code}            → Redirect to original URL
  GET  /analytics               → Stats page (all links + click counts)
  GET  /static/{path}           → Served automatically by StaticFiles mount

Interview talking points embedded as comments below.
"""

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app import models
from app.schemas import URLCreate
from app.utils import generate_short_code

# Create all tables defined in models.py if they don't already exist.
# This runs once at startup. In production you'd use Alembic migrations instead,
# but for a project at this scale, create_all is perfectly fine.
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="URL Shortener", version="1.0.0")

BASE_DIR = Path(__file__).resolve().parent.parent

# Mount the static/ directory so CSS (and any future assets) are served.
# After this, /static/style.css maps to static/style.css on disk.
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# Jinja2Templates points FastAPI to the templates/ folder.
# templates.TemplateResponse("index.html", {...}) renders that file with context.
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/health")
def health():
    return {"status": "ok"}


# ─────────────────────────────────────────────
# HOME — show the shorten form
# ─────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    """Render the home page with the URL shortening form."""
    return templates.TemplateResponse(request, "index.html", {})


# ─────────────────────────────────────────────
# SHORTEN — handle form POST, create DB record
# ─────────────────────────────────────────────

@app.post("/shorten", response_class=HTMLResponse)
def shorten_url(
    request: Request,
    original_url: str = Form(...),
    custom_alias: str = Form(""),
    expires_in_days: str = Form(""),
    db: Session = Depends(get_db),
):
    """
    Accepts a form submission, validates input, writes to DB, returns result page.

    Why Form(...) instead of a JSON body?
      HTML forms submit as application/x-www-form-urlencoded, not JSON.
      FastAPI's Form() reads from that content type.
      '...' means the field is required; Form("") sets an empty string default.

    Why return HTMLResponse (rendered template) instead of a redirect?
      A redirect to a "success" page would lose the short URL data.
      We render inline so the user sees their new short link immediately.
    """
    error = None
    result = None

    # ── Validate with Pydantic manually (since this is a form, not a JSON body) ──
    try:
        data = URLCreate(
            original_url=original_url,
            custom_alias=custom_alias.strip() or None,
            expires_in_days=int(expires_in_days) if expires_in_days.strip() else None,
        )
    except Exception as e:
        error = str(e)
        return templates.TemplateResponse(
            request, "index.html", {"error": error}, status_code=422
        )

    # ── Determine the short code ──────────────────────────────────────────────
    if data.custom_alias:
        # User provided a custom alias — check it isn't already taken.
        existing = db.query(models.URL).filter(
            models.URL.short_code == data.custom_alias
        ).first()
        if existing:
            error = f"The alias '{data.custom_alias}' is already taken. Try another."
            return templates.TemplateResponse(
                request, "index.html", {"error": error}, status_code=409
            )
        short_code = data.custom_alias
    else:
        # Auto-generate a Base62 code, retry on the rare collision.
        # Interview talking point: "I retry in a loop, but statistically
        # at low DB fill rates (<1%) the first attempt almost always succeeds."
        for _ in range(5):  # Max 5 attempts before giving up
            short_code = generate_short_code()
            if not db.query(models.URL).filter(models.URL.short_code == short_code).first():
                break
        else:
            error = "Could not generate a unique short code. Please try again."
            return templates.TemplateResponse(
                request, "index.html", {"error": error}, status_code=500
            )

    # ── Calculate expiry datetime ─────────────────────────────────────────────
    expires_at = None
    if data.expires_in_days:
        expires_at = datetime.utcnow() + timedelta(days=data.expires_in_days)

    # ── Write to database ─────────────────────────────────────────────────────
    url_record = models.URL(
        original_url=str(data.original_url),
        short_code=short_code,
        expires_at=expires_at,
    )
    db.add(url_record)
    db.commit()
    db.refresh(url_record)  # Reload from DB to get auto-set fields (id, created_at)

    result = url_record
    return templates.TemplateResponse(
        request, "index.html", {"result": result}
    )


# ─────────────────────────────────────────────
# ANALYTICS — stats page
# MUST come before /{short_code} so FastAPI
# doesn't treat "analytics" as a short code.
# ─────────────────────────────────────────────

@app.get("/analytics", response_class=HTMLResponse)
def analytics(request: Request, db: Session = Depends(get_db)):
    """
    Display all shortened URLs with their click counts and expiry info.

    IMPORTANT: This route MUST be defined BEFORE /{short_code} in the file.
    FastAPI registers routes in order. If /{short_code} came first, the
    string "analytics" would be matched as a short_code and this page
    would never be reached.

    Interview talking point:
      "Route ordering matters in FastAPI (and most web frameworks). Specific
       routes must come before wildcard/parameterized routes. I learned this
       when /analytics kept returning 404 until I reordered the routes."
    """
    urls = db.query(models.URL).order_by(models.URL.created_at.desc()).all()
    now = datetime.utcnow()
    return templates.TemplateResponse(
        request, "analytics.html", {"urls": urls, "now": now}
    )


# ─────────────────────────────────────────────
# REDIRECT — the core feature
# ─────────────────────────────────────────────

@app.get("/{short_code}")
def redirect_to_url(short_code: str, db: Session = Depends(get_db)):
    """
    Look up short_code in DB, check expiry, increment clicks, then redirect.

    Interview talking point — 301 vs 302:
      301 Permanent Redirect: browsers cache this. After the first visit,
        the browser goes directly to the original URL without hitting our server.
        Pros: faster for repeat users, less server load.
        Cons: if we ever update the destination, cached browsers won't see it.

      302 Temporary Redirect: browsers re-check our server every time.
        Pros: we can change the destination anytime (useful for A/B testing).
        Cons: every click hits our server, so we get accurate click counts.

      We use 302 here so our click counter stays accurate and so we can
      update or expire links on the fly. This is correct for a URL shortener.

    Interview talking point — expiry via datetime check:
      No background job needed. We check expires_at on every redirect.
      The trade-off: expired links stay in the DB, wasting a small amount
      of space. At this scale, that's acceptable. At scale, we'd add a
      periodic cleanup job or TTL at the cache layer.
    """
    url_record = db.query(models.URL).filter(
        models.URL.short_code == short_code
    ).first()

    if not url_record:
        raise HTTPException(status_code=404, detail="Short URL not found.")

    # Check expiry
    if url_record.expires_at and datetime.utcnow() > url_record.expires_at:
        raise HTTPException(
            status_code=410,  # 410 Gone — more precise than 404 for expired resources
            detail="This link has expired.",
        )

    # Increment click counter
    url_record.clicks += 1
    db.commit()

    # 302 Temporary Redirect — preserves our ability to count clicks and expire links
    return RedirectResponse(url=url_record.original_url, status_code=302)
