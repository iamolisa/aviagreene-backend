# AviaGreene Backend — Render Deployment

Flask REST API serving JSON to the AviaGreene frontend (hosted on Hostinger).

## Files
- `app.py` — Flask app with all API routes
- `requirements.txt` — Python dependencies
- `Procfile` — Gunicorn start command for Render
- `render.yaml` — Optional Infrastructure-as-Code for Render
- `.env.example` — Environment variable template

## Deploy to Render

1. Push this folder to a GitHub repo (e.g. `aviagreene-backend`)
2. Go to https://render.com → **New Web Service**
3. Connect your GitHub repo
4. Set these environment variables in Render dashboard:

| Variable | Value |
|---|---|
| `SECRET_KEY` | Long random string |
| `DATABASE_URL` | Render PostgreSQL connection string (see below) |
| `ADMIN_USERNAME` | Your admin username |
| `ADMIN_PASSWORD` | Your admin password |
| `SENDGRID_API_KEY` | Your SendGrid API key |
| `SENDGRID_FROM_EMAIL` | ops@aviagreene.com |
| `ADMIN_EMAIL` | ops@aviagreene.com |
| `ALLOWED_ORIGINS` | https://www.aviagreene.com,https://aviagreene.com |

5. Add a **PostgreSQL** database in Render → copy the connection string to `DATABASE_URL`
6. Build command: `pip install -r requirements.txt`
7. Start command: `gunicorn app:app`

Your backend URL will be: `https://aviagreene-backend.onrender.com`
(update `BACKEND_URL` in `static/js/api.js` on the frontend)

## API Endpoints

### Public
- `GET  /api/testimonials` — approved testimonials
- `POST /api/testimonials/submit` — submit a testimonial
- `GET  /api/blog` — published blog posts
- `GET  /api/blog/<slug>` — single blog post
- `POST /api/quote` — submit a quote request

### Admin (session-protected)
- `POST /api/admin/login`
- `POST /api/admin/logout`
- `GET  /api/admin/dashboard`
- `GET  /api/admin/quotes`
- `POST /api/admin/quotes/<id>/status`
- `POST /api/admin/quotes/<id>/delete`
- `GET  /api/admin/quotes/export` (CSV download)
- `GET  /api/admin/blog`
- `POST /api/admin/blog`
- `PUT  /api/admin/blog/<id>`
- `DELETE /api/admin/blog/<id>`
- `GET  /api/admin/testimonials`
- `POST /api/admin/testimonials/<id>/approve`
- `POST /api/admin/testimonials/<id>/unapprove`
- `POST /api/admin/testimonials/<id>/delete`
- `GET  /api/admin/activity`
