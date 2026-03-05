# Algobets AI - Render.com Deployment Guide

## Quick Deploy Steps

### Step 1: Push Backend to GitHub

Create a new GitHub repository for the backend and push the files:

```bash
cd /workspace/algobets-ai/backend
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/algobets-backend.git
git push -u origin main
```

### Step 2: Deploy to Render.com

1. Go to https://dashboard.render.com
2. Click "New +" and select "Web Service"
3. Connect your GitHub repository
4. Configure the service:
   - **Name**: algobets-backend
   - **Runtime**: Python
   - **Build Command**: (leave blank - uses requirements.txt)
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Click "Create Web Service"

### Step 3: Get Your Permanent URL

Once deployed, Render.com will give you a URL like:
`https://algobets-backend.onrender.com`

### Step 4: Update Frontend

Update the frontend to use your new permanent backend URL:

```bash
cd /workspace/algobets-ai/frontend
```

Edit `.env.local` and change:
```
NEXT_PUBLIC_BACKEND_URL=https://algobets-backend.onrender.com
```

Then rebuild and deploy:
```bash
npm run build
```

Deploy the `out` folder to get a new frontend URL.

## Environment Variables (Optional)

In Render.com, you can set these environment variables:
- `STRIPE_SECRET_KEY` - Your Stripe secret key
- `STRIPE_WEBHOOK_SECRET` - Stripe webhook secret
- `BACKEND_API_KEY` - Custom API key for authentication
- `FRONTEND_URL` - Your frontend URL (for CORS)
- `ODDS_API_KEY` - Override the default Odds API key
- `SUPABASE_URL` - Override Supabase URL
- `SUPABASE_ANON_KEY` - Override Supabase anon key
- `SUPABASE_SERVICE_KEY` - Override Supabase service key

## Files Ready for Deployment

- ✅ `requirements.txt` - Python dependencies
- ✅ `Procfile` - Render.com startup command
- ✅ `runtime.txt` - Python 3.11.0
- ✅ `main.py` - FastAPI application
