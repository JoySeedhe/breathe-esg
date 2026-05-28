# Deployment Guide

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `DATABASE_URL` | Yes (prod) | SQLite locally | PostgreSQL connection string |
| `SECRET_KEY` | Yes (prod) | dev fallback | Django secret key. Render auto-generates via `render.yaml` |
| `DEBUG` | No | `True` | Set to `0` or `False` in production |
| `ALLOWED_HOSTS` | No | `*` | Comma-separated. Use `.onrender.com` for Render |

---

## Option A: Render (Recommended)

### Prerequisites
- GitHub repo with all code pushed
- Render account (free tier works)

### Steps

1. **Push to GitHub**
   ```bash
   git init
   git add -A
   git commit -m "Initial commit"
   git remote add origin git@github.com:YOUR_USER/breathe-esg.git
   git push -u origin main
   ```

2. **Create Render Blueprint**
   - Go to https://dashboard.render.com
   - Click **New → Blueprint**
   - Connect your GitHub repo
   - Render reads `render.yaml` and creates:
     - A **Web Service** (Python, free tier)
     - A **PostgreSQL database** (free tier)
   - Click **Apply**

3. **Wait for build**
   The `build.sh` script runs automatically:
   - Installs Python dependencies
   - Installs Node.js dependencies and builds the React frontend
   - Runs `collectstatic`
   - Runs `migrate`
   - Seeds the demo client and sample data

4. **Verify**
   - Render gives you a URL like `https://breathe-esg-xxxx.onrender.com`
   - Visit the URL — you should see the React analyst dashboard
   - The dashboard auto-sends `X-Client-ID: demo` with every API request
   - You should see ~30 seeded records across SAP/UTILITY/TRAVEL sources

### Manual Render Setup (if Blueprint doesn't work)

1. **Create PostgreSQL** — New → PostgreSQL, free tier. Copy the Internal Database URL.

2. **Create Web Service** — New → Web Service, connect repo.
   - Runtime: **Python 3**
   - Build command: `chmod +x build.sh && ./build.sh`
   - Start command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 3`
   - Add environment variables:
     - `DATABASE_URL` = (paste Internal Database URL)
     - `SECRET_KEY` = (generate a random 50-char string)
     - `DEBUG` = `0`
     - `ALLOWED_HOSTS` = `.onrender.com`

---

## Option B: Railway

### Steps

1. **Push to GitHub** (same as above)

2. **Create Railway project**
   - Go to https://railway.app
   - New Project → Deploy from GitHub Repo
   - Select your repo

3. **Add PostgreSQL**
   - In the project, click **+ New** → **Database** → **PostgreSQL**
   - Railway auto-sets `DATABASE_URL` in the web service

4. **Set environment variables**
   In the web service settings → Variables:
   ```
   SECRET_KEY=<generate-a-random-string>
   DEBUG=0
   ALLOWED_HOSTS=.railway.app
   ```

5. **Railway auto-detects the Dockerfile**
   It reads `railway.json` for the start command, which runs
   migrations + seed + gunicorn.

6. **Verify**
   - Railway gives you a URL like `https://breathe-esg-production.up.railway.app`
   - Visit it — React dashboard should load with seeded data

---

## Option C: Local Docker

```bash
# Build and run
docker-compose up --build

# Visit http://localhost:8000
# Dashboard loads with seeded data
```

---

## How It Works in Production

```
Browser → https://breathe-esg.onrender.com/
         │
         ├── /api/*          → Django REST API (with X-Client-ID header)
         ├── /admin/         → Django admin
         ├── /static/*       → Whitenoise serves static files (incl. React build)
         └── /* (catch-all)  → Django serves frontend/dist/index.html as template
                               → React app loads, makes API calls to /api/
```

The React build output (`frontend/dist/`) is collected by `collectstatic` into
`staticfiles/frontend/`. The Vite `base` config is set to `/static/frontend/`
in production, so JS/CSS asset URLs resolve correctly.

---

## Post-Deploy Checklist

- [ ] Visit the live URL — React dashboard loads
- [ ] Check that records table shows ~30 seeded records
- [ ] Upload a sample file (use the files from `sample_data/` in the repo)
- [ ] Select records → Batch Approve → verify status changes
- [ ] Click a record → verify detail panel with metadata + audit trail
- [ ] Approve a record → click Lock → verify it shows LOCKED
- [ ] Visit `/admin/` — Django admin works (create a superuser first via shell)

## Creating a Django Admin Superuser

On Render, use the Shell tab in the web service dashboard:
```bash
python manage.py createsuperuser
```

On Railway, use the Railway CLI:
```bash
railway run python manage.py createsuperuser
```

---

## Submission Checklist

- [ ] Push all code (including docs/*.md files) to a **private** GitHub repo
- [ ] Share repo access with the reviewer email addresses
- [ ] Email the assignment with:
  - Live URL (e.g., `https://breathe-esg-xxxx.onrender.com`)
  - Test instructions: "Visit the URL. Records are pre-seeded. Use filters, batch approve, and lock to test the workflow."
  - Note: "Frontend sends `X-Client-ID: demo` automatically. No login required for the prototype."
  - Link to the GitHub repo
