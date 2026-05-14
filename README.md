# 🔬 OncoLens — AI-Powered Cancer Detection Platform

A production-ready medical imaging web application that uses a CNN (TensorFlow/Keras) for binary cancer classification (Benign vs. Malignant), built with Flask, Supabase, and Razorpay.

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Frontend                         │
│  HTML5 + CSS Variables (Dark/Light) + Vanilla JS    │
│  Pages: Index · Dashboard · Subscription · Admin   │
│         About · Contact · Support                   │
└──────────────────┬──────────────────────────────────┘
                   │ HTTP / Fetch API
┌──────────────────▼──────────────────────────────────┐
│                Flask Backend (app.py)               │
│  Routes: /predict · /create-order · /verify-payment │
│          /admin · /chat · /signup · /login          │
└────────┬─────────────────────┬───────────────────────┘
         │                     │
┌────────▼────────┐   ┌────────▼────────────────────┐
│  TensorFlow     │   │  Supabase                   │
│  CNN Model      │   │  PostgreSQL + Auth          │
│  224×224×3 RGB  │   │  profiles table + RLS       │
└─────────────────┘   └─────────────────────────────┘
                               │
                   ┌───────────▼─────────────┐
                   │  Razorpay               │
                   │  Order + Verification   │
                   └─────────────────────────┘
```

---

## 📁 File Structure

```
/
├── app.py                     # Flask routes, auth, prediction, payments
├── train.py                   # CNN training script (MobileNetV2 transfer learning)
├── schema.sql                 # Supabase PostgreSQL schema + triggers
├── requirements.txt           # Python dependencies
├── Procfile                   # Gunicorn start command
├── render.yaml                # Render.com deployment config
├── railway.json               # Railway.app deployment config
├── .env.example               # Environment variable template
├── .gitignore
├── models/
│   └── cancer_model.keras     # Trained CNN model
├── static/
│   ├── css/
│   │   └── style.css          # CSS variables, dark/light, full UI
│   └── js/
│       ├── main.js            # Theme toggle, accordion, scroll animations
│       ├── razorpay.js        # Razorpay order creation + verification
│       └── chat.js            # Floating chatbot widget
└── templates/
    ├── base.html              # Base layout: navbar, chatbot, footer
    ├── index.html             # Landing page: hero, features, CTA
    ├── auth.html              # Login + Signup (tabbed)
    ├── dashboard.html         # File upload + CNN prediction + result meter
    ├── subscription.html      # Pricing cards + Razorpay checkout
    ├── admin.html             # User table + system stats (admin only)
    ├── about.html             # Project mission + model performance
    ├── contact.html           # Contact form
    └── support.html           # Accordion FAQ
```

---

## 🚀 Quick Start (Local Development)

### 1. Clone & install dependencies

```bash
git clone https://github.com/youruser/oncolens.git
cd oncolens
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your Supabase URL, keys, and Razorpay credentials
```

### 3. Set up Supabase

1. Create a project at [supabase.com](https://supabase.com)
2. Go to **SQL Editor** and run the contents of `schema.sql`
3. Copy your **Project URL** and **anon public key** to `.env`
4. To make yourself an admin:
   ```sql
   UPDATE public.profiles SET role = 'admin' WHERE email = 'you@email.com';
   ```

### 4. Add your model

Place your trained `.keras` or `.h5` model at `models/cancer_model.keras`.  
The app also works in **demo mode** (random predictions) if no model file is present.

### 5. Run the app

```bash
python app.py
# Open http://localhost:5000
```

---

## 🧠 Training the CNN

```bash
# Expected dataset structure:
# dataset/train/benign/*.jpg
# dataset/train/malignant/*.jpg
# dataset/val/benign/*.jpg
# dataset/val/malignant/*.jpg

python train.py \
  --data_dir ./dataset \
  --epochs 15 \
  --finetune 10 \
  --batch_size 32 \
  --output ./models/cancer_model.keras
```

The script uses **MobileNetV2** (ImageNet weights) with a two-phase training approach:
- **Phase 1**: Frozen base, train classification head only
- **Phase 2**: Unfreeze last 30 layers for fine-tuning

---

## 💳 Razorpay Setup

1. Create an account at [razorpay.com](https://razorpay.com)
2. Go to **Settings → API Keys** and generate test keys
3. Add `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to `.env`
4. The checkout amount is set to ₹499 (49900 paise) in `app.py`

---

## 🔐 User Roles & Access Control

| Route       | Free User | Pro User | Admin |
|-------------|-----------|----------|-------|
| `/`         | ✅        | ✅       | ✅    |
| `/dashboard`| ✅ (5/mo) | ✅ ∞     | ✅    |
| `/predict`  | ✅ (5/mo) | ✅ ∞     | ✅    |
| `/subscription` | ✅    | ✅       | ✅    |
| `/admin`    | ❌        | ❌       | ✅    |

---

## ☁️ Deployment

### Render.com

```bash
# Push to GitHub, then:
# 1. New Web Service → Connect repo
# 2. Set env vars in Render Dashboard
# 3. render.yaml handles the rest
```

### Railway.app

```bash
# Install Railway CLI:
npm install -g @railway/cli
railway login
railway init
railway up
# Set env vars: railway variables set KEY=value
```

### Manual (any VPS)

```bash
gunicorn app:app \
  --workers 2 \
  --threads 2 \
  --timeout 120 \
  --bind 0.0.0.0:5000
```

---

## ⚠️ Disclaimer

OncoLens is a **research tool only** and is not intended for clinical diagnosis. Always consult a qualified oncologist for medical decisions.

---

## 📊 Model Performance (from training_history.png)

| Metric            | Value  |
|-------------------|--------|
| Val Accuracy (best) | ~92% |
| Val Loss (best)   | ~0.674 |
| Input Size        | 224×224×3 |
| Architecture      | MobileNetV2 + custom head |
| Classes           | Benign / Malignant |
