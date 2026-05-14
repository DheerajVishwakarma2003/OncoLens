import os, hmac, hashlib, razorpay, numpy as np
from io import BytesIO
from functools import wraps
from dotenv import load_dotenv
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, session, flash)
from PIL import Image
import tensorflow as tf
from supabase import create_client, Client

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-me")

# ── Supabase ────────────────────────────────────────────────────────────────
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY", "")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL else None

# ── Razorpay ────────────────────────────────────────────────────────────────
RZP_KEY_ID     = os.getenv("RAZORPAY_KEY_ID", "")
RZP_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
rzp_client     = razorpay.Client(auth=(RZP_KEY_ID, RZP_KEY_SECRET)) if RZP_KEY_ID else None

# ── ML Model ────────────────────────────────────────────────────────────────
MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "cancer_model.keras")
model = None

def load_model():
    global model
    if os.path.exists(MODEL_PATH):
        try:
            model = tf.keras.models.load_model(MODEL_PATH)
            print("✅ Model loaded")
        except Exception as e:
            print(f"⚠ Model error: {e}")
    else:
        print("⚠ No model file — using mock predictions")

load_model()

IMG_SIZE    = (224, 224)
CLASS_NAMES = ["Benign", "Malignant"]

def preprocess_image(data: bytes) -> np.ndarray:
    img = Image.open(BytesIO(data)).convert("RGB").resize(IMG_SIZE)
    arr = np.array(img, dtype=np.float32) / 255.0
    return np.expand_dims(arr, 0)

# ── Helpers ─────────────────────────────────────────────────────────────────
VALID_ROLES = {"doctor", "patient", "admin"}

def normalize_role(r):
    """Map legacy 'user' → 'patient'; keep valid roles as-is."""
    if r in VALID_ROLES:
        return r
    return "patient"

def get_profile(user_id: str) -> dict:
    """Fetch profile row from Supabase. Returns {} on failure."""
    if not supabase:
        return {}
    try:
        res = supabase.table("profiles").select("*").eq("id", user_id).maybe_single().execute()
        return res.data or {}
    except Exception as e:
        print(f"get_profile error: {e}")
        return {}

def sync_session_role(user_id: str):
    """Re-read role from DB and write it into the session."""
    profile = get_profile(user_id)
    role = normalize_role(profile.get("role", "patient"))
    session["role"]      = role
    session["full_name"] = profile.get("full_name") or session.get("email", "").split("@")[0]
    return profile

# ── Decorators ───────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated

def doctor_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") not in ("doctor", "admin"):
            flash("This feature is for doctors only.", "warning")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated

# ── Auth ─────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email     = request.form.get("email",     "").strip()
        password  = request.form.get("password",  "")
        role      = request.form.get("role",      "patient")
        role      = role if role in ("doctor", "patient") else "patient"

        if not full_name:
            flash("Full name is required.", "danger")
            return render_template("auth.html", mode="signup")

        if not supabase:
            # Demo mode
            session.update({"user_id": "demo", "email": email,
                            "full_name": full_name, "role": role})
            flash("Signed up (demo mode).", "info")
            return redirect(url_for("dashboard"))

        try:
            res = supabase.auth.sign_up({
                "email": email,
                "password": password,
                "options": {"data": {"role": role, "full_name": full_name}},
            })
            if res.user:
                # Also write to profiles directly (belt-and-suspenders)
                try:
                    supabase.table("profiles").upsert({
                        "id":        res.user.id,
                        "email":     email,
                        "full_name": full_name,
                        "role":      role,
                    }).execute()
                except Exception as e:
                    print(f"profiles upsert: {e}")
                flash("Account created! Check your email to verify, then log in.", "success")
                return redirect(url_for("login"))
            flash("Signup failed. Please try again.", "danger")
        except Exception as e:
            flash(str(e), "danger")

    return render_template("auth.html", mode="signup")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email    = request.form.get("email",    "").strip()
        password = request.form.get("password", "")

        if not supabase:
            # Demo mode — derive role from email for testing
            role = "admin" if "admin" in email else "doctor" if "doctor" in email else "patient"
            session.update({"user_id": "demo", "email": email,
                            "full_name": email.split("@")[0], "role": role})
            flash("Logged in (demo mode).", "info")
            return redirect(url_for("dashboard"))

        try:
            res = supabase.auth.sign_in_with_password({"email": email, "password": password})
            if res.user:
                session["user_id"] = res.user.id
                session["email"]   = res.user.email
                # Always fetch role from profiles table — never trust JWT alone
                sync_session_role(res.user.id)
                return redirect(url_for("dashboard"))
            flash("Invalid email or password.", "danger")
        except Exception as e:
            flash(str(e), "danger")

    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    if supabase:
        try: supabase.auth.sign_out()
        except Exception: pass
    session.clear()
    return redirect(url_for("index"))


# ── Dashboard ────────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    # Always re-sync role from DB on dashboard load
    profile = sync_session_role(session["user_id"]) if supabase else {}
    profile.setdefault("prediction_count", 0)
    profile.setdefault("is_subscribed", False)
    return render_template("dashboard.html", profile=profile, rzp_key=RZP_KEY_ID)


# ── Patient API (JSON, used by dashboard dropdown) ───────────────────────────
@app.route("/api/patients")
@login_required
@doctor_required
def api_patients():
    uid = session["user_id"]
    if supabase and uid != "demo":
        try:
            res = supabase.table("patients").select(
                "id,full_name,age,gender,patient_ref_id,phone,email,medical_history,symptoms,notes"
            ).eq("doctor_id", uid).order("full_name").execute()
            return jsonify(res.data or [])
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    return jsonify([
        {"id": "d1", "full_name": "Jane Doe (Demo)", "age": 45, "gender": "Female", "patient_ref_id": "P001"},
        {"id": "d2", "full_name": "John Smith (Demo)", "age": 60, "gender": "Male",   "patient_ref_id": "P002"},
    ])


# ── Patient CRUD ──────────────────────────────────────────────────────────────
@app.route("/patients")
@login_required
@doctor_required
def patients():
    uid  = session["user_id"]
    rows = []
    if supabase and uid != "demo":
        try:
            res  = supabase.table("patients").select("*").eq("doctor_id", uid).order("created_at", desc=True).execute()
            rows = res.data or []
        except Exception as e:
            flash(str(e), "danger")
    return render_template("patients.html", patients=rows)


@app.route("/patients/new", methods=["GET", "POST"])
@login_required
@doctor_required
def new_patient():
    if request.method == "POST":
        uid     = session["user_id"]
        age_raw = request.form.get("age", "").strip()
        row = {
            "doctor_id":       uid,
            "full_name":       request.form.get("full_name",       "").strip(),
            "age":             int(age_raw) if age_raw.isdigit() else None,
            "gender":          request.form.get("gender",          "").strip() or None,
            "phone":           request.form.get("phone",           "").strip() or None,
            "email":           request.form.get("email",           "").strip() or None,
            "patient_ref_id":  request.form.get("patient_ref_id", "").strip() or None,
            "medical_history": request.form.get("medical_history", "").strip() or None,
            "symptoms":        request.form.get("symptoms",        "").strip() or None,
            "notes":           request.form.get("notes",           "").strip() or None,
        }

        if not row["full_name"]:
            flash("Patient full name is required.", "danger")
            return render_template("patient_form.html", patient={}, mode="new")

        # Remove None so Supabase doesn't complain
        clean = {k: v for k, v in row.items() if v is not None}
        clean["doctor_id"] = uid

        if supabase and uid != "demo":
            try:
                res = supabase.table("patients").insert(clean).execute()
                if res.data:
                    pid = res.data[0]["id"]
                    flash(f"Patient '{row['full_name']}' added.", "success")
                    return redirect(url_for("dashboard") + f"?pid={pid}")
            except Exception as e:
                flash(str(e), "danger")
        else:
            flash("Patient added (demo mode).", "info")
            return redirect(url_for("dashboard"))

    return render_template("patient_form.html", patient={}, mode="new")


@app.route("/patients/<pid>/edit", methods=["GET", "POST"])
@login_required
@doctor_required
def edit_patient(pid):
    uid     = session["user_id"]
    patient = {}

    if supabase and uid != "demo":
        try:
            res     = supabase.table("patients").select("*").eq("id", pid).eq("doctor_id", uid).maybe_single().execute()
            patient = res.data or {}
        except Exception as e:
            flash(str(e), "danger")
            return redirect(url_for("patients"))

    if request.method == "POST":
        age_raw = request.form.get("age", "").strip()
        row = {
            "full_name":       request.form.get("full_name",       "").strip(),
            "age":             int(age_raw) if age_raw.isdigit() else None,
            "gender":          request.form.get("gender",          "").strip() or None,
            "phone":           request.form.get("phone",           "").strip() or None,
            "email":           request.form.get("email",           "").strip() or None,
            "patient_ref_id":  request.form.get("patient_ref_id", "").strip() or None,
            "medical_history": request.form.get("medical_history", "").strip() or None,
            "symptoms":        request.form.get("symptoms",        "").strip() or None,
            "notes":           request.form.get("notes",           "").strip() or None,
        }
        if supabase and uid != "demo":
            try:
                supabase.table("patients").update(row).eq("id", pid).eq("doctor_id", uid).execute()
                flash("Patient updated.", "success")
                return redirect(url_for("patients"))
            except Exception as e:
                flash(str(e), "danger")

    return render_template("patient_form.html", patient=patient, mode="edit")


@app.route("/patients/<pid>/history")
@login_required
@doctor_required
def patient_history(pid):
    uid     = session["user_id"]
    patient = {}
    preds   = []

    if supabase and uid != "demo":
        try:
            r1      = supabase.table("patients").select("*").eq("id", pid).eq("doctor_id", uid).maybe_single().execute()
            patient = r1.data or {}
            r2      = supabase.table("predictions").select("*").eq("patient_id", pid).order("created_at", desc=True).execute()
            preds   = r2.data or []
        except Exception as e:
            flash(str(e), "danger")

    return render_template("patient_history.html", patient=patient, predictions=preds)


# ── Predict ───────────────────────────────────────────────────────────────────
@app.route("/predict", methods=["POST"])
@login_required
def predict():
    uid     = session["user_id"]
    profile = get_profile(uid) if supabase else {"prediction_count": 0, "is_subscribed": False}

    if not profile.get("is_subscribed") and profile.get("prediction_count", 0) >= 5:
        return jsonify({"error": "free_limit", "message": "Free limit reached. Please upgrade."}), 403

    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    file_bytes = request.files["image"].read()
    patient_id = request.form.get("patient_id", "").strip() or None

    # Fetch patient details if linked
    patient_data = None
    if patient_id and supabase and uid != "demo":
        try:
            r            = supabase.table("patients").select("*").eq("id", patient_id).eq("doctor_id", uid).maybe_single().execute()
            patient_data = r.data
        except Exception:
            pass

    # Inference
    if model:
        arr  = preprocess_image(file_bytes)
        pred = model.predict(arr)[0]
        if len(pred) == 1:
            score      = float(pred[0])
            idx        = 1 if score >= 0.5 else 0
            confidence = score if idx == 1 else 1 - score
        else:
            idx        = int(np.argmax(pred))
            confidence = float(pred[idx])
        label = CLASS_NAMES[idx]
    else:
        import random
        idx        = random.randint(0, 1)
        confidence = random.uniform(0.60, 0.99)
        label      = CLASS_NAMES[idx]

    # Persist
    if supabase and uid != "demo":
        try:
            supabase.table("profiles").update(
                {"prediction_count": profile.get("prediction_count", 0) + 1}
            ).eq("id", uid).execute()
        except Exception: pass
        try:
            rec = {"doctor_id": uid, "label": label,
                   "confidence": round(confidence * 100, 2), "is_malignant": idx == 1}
            if patient_id:
                rec["patient_id"] = patient_id
            supabase.table("predictions").insert(rec).execute()
        except Exception: pass

    return jsonify({
        "label":      label,
        "confidence": round(confidence * 100, 2),
        "malignant":  idx == 1,
        "patient":    patient_data,
    })


# ── Subscription ──────────────────────────────────────────────────────────────
@app.route("/subscription")
@login_required
def subscription():
    profile = get_profile(session["user_id"])
    return render_template("subscription.html", profile=profile, rzp_key=RZP_KEY_ID)

@app.route("/create-order", methods=["POST"])
@login_required
def create_order():
    if not rzp_client:
        return jsonify({"error": "Razorpay not configured"}), 500
    order = rzp_client.order.create({"amount": 49900, "currency": "INR", "payment_capture": 1})
    return jsonify(order)

@app.route("/verify-payment", methods=["POST"])
@login_required
def verify_payment():
    data     = request.get_json() or {}
    body     = f"{data.get('razorpay_order_id')}|{data.get('razorpay_payment_id')}"
    expected = hmac.new(RZP_KEY_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()
    if hmac.compare_digest(expected, data.get("razorpay_signature", "")):
        uid = session["user_id"]
        if supabase and uid != "demo":
            supabase.table("profiles").update({"is_subscribed": True}).eq("id", uid).execute()
        session["subscribed"] = True
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Signature mismatch"}), 400


# ── Admin ─────────────────────────────────────────────────────────────────────
@app.route("/admin")
@login_required
@admin_required
def admin():
    users = []
    if supabase:
        try:
            res   = supabase.table("profiles").select("*").execute()
            users = res.data or []
        except Exception as e:
            flash(str(e), "danger")
    return render_template("admin.html", users=users)


# ── Chatbot ───────────────────────────────────────────────────────────────────
FAQ = {
    "benign":     "A benign tumor is non-cancerous and does not invade nearby tissues.",
    "malignant":  "A malignant tumor is cancerous and can spread to other parts of the body.",
    "biopsy":     "A biopsy involves removing a small tissue sample for microscopic examination.",
    "mammogram":  "A mammogram is an X-ray imaging technique used to detect breast cancer early.",
    "treatment":  "Common treatments include surgery, radiation, chemotherapy, and immunotherapy.",
    "symptoms":   "Symptoms include unusual lumps, skin changes, nipple discharge, or persistent pain.",
    "prevention": "Prevention: healthy diet, regular exercise, no smoking, limit alcohol intake.",
    "accuracy":   "Our CNN model achieves ~92% accuracy on the validation dataset.",
    "upload":     "Upload a dermoscopy or histology image (JPG/PNG) from the dashboard.",
    "subscribe":  "The Pro plan is ₹499/month for unlimited predictions.",
    "patient":    "Doctors can select or add a patient before each scan on the dashboard.",
}

@app.route("/chat", methods=["POST"])
def chat():
    msg = (request.get_json() or {}).get("message", "").lower()
    for key, ans in FAQ.items():
        if key in msg:
            return jsonify({"reply": ans})
    return jsonify({"reply": "Ask me about 'benign', 'malignant', 'treatment', 'symptoms', or 'patient'."})


# ── Static pages ──────────────────────────────────────────────────────────────
@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        flash("Message received! We'll reply within 24 hours.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html")

@app.route("/support")
def support():
    return render_template("support.html")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)