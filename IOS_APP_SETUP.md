# iOS App Setup Guide

This guide will help you build a native iOS app from the Golf Swing Analyzer.

## Prerequisites

1. **Mac computer** (required for iOS development)
2. **Xcode** installed from App Store
3. **Node.js** installed (download from https://nodejs.org)
4. **Apple Developer Account** ($99/year for App Store distribution)

## Option 1: Capacitor (Recommended)

Capacitor wraps your web app into a native iOS container.

### Step 1: Install Node.js dependencies

```bash
cd "c:\Users\mikae\Documents\Swing analyse\api"

# Initialize npm project
npm init -y

# Install Capacitor
npm install @capacitor/core @capacitor/cli @capacitor/ios
```

### Step 2: Initialize Capacitor

```bash
npx cap init "Golf Swing Analyzer" "com.swinganalyzer.app" --web-dir=static
```

### Step 3: Add iOS platform

```bash
npx cap add ios
```

### Step 4: Copy web assets and open in Xcode

```bash
npx cap copy ios
npx cap open ios
```

### Step 5: In Xcode

1. Select your Apple Developer team in project settings
2. Set bundle identifier to something unique (e.g., com.yourname.swinganalyzer)
3. Build and run on simulator or device

---

## Option 2: PWA on iOS (No App Store)

Your current PWA already works on iOS Safari:

1. Open Safari on iPhone
2. Navigate to `http://YOUR_PC_IP:8000`
3. Tap Share button → "Add to Home Screen"
4. The app icon appears on your home screen

**Limitations:**
- Must be on same WiFi as your PC
- No App Store distribution
- Some iOS restrictions on camera/file access

---

## Option 3: TestFlight Distribution

For sharing with testers without App Store:

1. Complete Capacitor setup above
2. In Xcode: Product → Archive
3. Upload to App Store Connect
4. Add testers in TestFlight section
5. Testers install via TestFlight app

---

## iOS-Specific Code Changes

For better iOS experience, update `api/static/index.html`:

```html
<!-- Add to <head> section -->
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="SwingAI">
<link rel="apple-touch-icon" href="/static/icon-192.png">

<!-- For iPhone X notch -->
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
```

Update `api/static/style.css` to handle the notch:

```css
/* Safe area for notched iPhones */
body {
    padding-top: env(safe-area-inset-top);
    padding-bottom: env(safe-area-inset-bottom);
    padding-left: env(safe-area-inset-left);
    padding-right: env(safe-area-inset-right);
}
```

---

## Hosting for Remote Access

To use the app from anywhere (not just local WiFi):

### Option A: Ngrok (Quick testing)
```bash
# Install ngrok
pip install pyngrok

# Run your API
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000

# In another terminal, expose it
ngrok http 8000
```
This gives you a public URL like `https://abc123.ngrok.io`

### Option B: Cloud Deployment
Deploy to a cloud service:
- **Render.com** (free tier available)
- **Railway.app**
- **DigitalOcean App Platform**
- **AWS/Google Cloud/Azure**

---

## File Structure for iOS

```
api/
├── static/
│   ├── index.html      # Main app
│   ├── style.css       # Styles
│   ├── app.js          # JavaScript
│   ├── manifest.json   # PWA manifest
│   ├── sw.js           # Service worker
│   ├── icon-192.png    # App icon
│   └── icon-512.png    # Large icon
├── main.py             # FastAPI backend
├── package.json        # npm config (after init)
├── capacitor.config.ts # Capacitor config
└── ios/                # iOS project (after cap add)
```

---

## Quick Start Commands

```bash
# 1. Install prerequisites (on Mac)
brew install node
npm install -g @capacitor/cli

# 2. Setup project
cd "path/to/Swing analyse/api"
npm init -y
npm install @capacitor/core @capacitor/cli @capacitor/ios

# 3. Initialize and build
npx cap init "Golf Swing Analyzer" "com.swinganalyzer.app" --web-dir=static
npx cap add ios
npx cap copy ios
npx cap open ios

# 4. Run backend (needed for API calls)
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Notes

- The iOS app will still need the Python backend running somewhere
- For a fully offline iOS app, you'd need to rewrite the ML code in Swift/CoreML
- TestFlight is the easiest way to share with friends before App Store
