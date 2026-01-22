# Deploy Golf Swing Analyzer to Cloud

Deploy your app so you can access it from your iPhone anywhere!

---

## Option A: Render.com (Recommended - Free Tier)

### Step 1: Create GitHub Repository

1. Go to https://github.com/new
2. Create a new repository named `golf-swing-analyzer`
3. Make it **Public** (required for free tier)

### Step 2: Push Your Code

Open terminal in your project folder and run:

```bash
cd "c:\Users\mikae\Documents\Swing analyse"

# Initialize git (if not already)
git init

# Add all files
git add .

# Create first commit
git commit -m "Golf Swing Analyzer app"

# Connect to GitHub (replace YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/golf-swing-analyzer.git

# Push to GitHub
git branch -M main
git push -u origin main
```

### Step 3: Deploy on Render

1. Go to https://render.com and sign up (free)
2. Click **"New +"** → **"Web Service"**
3. Connect your GitHub account
4. Select your `golf-swing-analyzer` repository
5. Settings:
   - **Name**: golf-swing-analyzer
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
6. Click **"Create Web Service"**

### Step 4: Wait for Deploy

- First deploy takes 5-10 minutes (downloading ML model)
- You'll get a URL like: `https://golf-swing-analyzer.onrender.com`

### Step 5: Use on iPhone

1. Open Safari on your iPhone
2. Go to your Render URL
3. Tap Share → **"Add to Home Screen"**
4. Done! Use the app anywhere!

---

## Option B: Railway.app (Alternative)

1. Go to https://railway.app and sign up with GitHub
2. Click **"New Project"** → **"Deploy from GitHub repo"**
3. Select your repository
4. Railway auto-detects Python and deploys
5. Get your URL from the dashboard

---

## Option C: Hugging Face Spaces (AI-Focused)

Good for ML apps, has GPU options:

1. Go to https://huggingface.co/spaces
2. Create new Space → Select "Docker"
3. Upload your code
4. It will build and deploy automatically

---

## Troubleshooting

### "Build failed"
- Check that `requirements.txt` is in the root folder
- Make sure `api/main.py` exists

### "App crashes on start"
- Check logs in Render dashboard
- Usually means missing dependency

### "MediaPipe model download fails"
The app downloads the model on first run. If it times out:
- The model is ~30MB
- First request may take 30-60 seconds
- Subsequent requests are fast

### "Out of memory"
- Free tiers have limited RAM (512MB)
- Upgrade to paid tier if processing fails on long videos

---

## Environment Variables (Optional)

If you need to configure anything:

| Variable | Description | Default |
|----------|-------------|---------|
| PORT | Server port | 8000 |
| MAX_VIDEO_SIZE | Max upload MB | 100 |

Set these in Render dashboard under "Environment".

---

## Costs

| Service | Free Tier | Paid |
|---------|-----------|------|
| Render | 750 hrs/month, spins down after 15min idle | $7/month always-on |
| Railway | $5 free credit/month | Pay as you go |
| Hugging Face | Free with limits | $9/month for more |

**Note**: Free tiers may have cold starts (30-60 sec) when app hasn't been used recently.

---

## Your App URL

After deploying, your app will be at:

```
https://golf-swing-analyzer.onrender.com
```

(or whatever name you chose)

Bookmark this on your iPhone and add to Home Screen!
