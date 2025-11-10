# app.py — Job Finder Bot (Phase 2)
# Features:
# ✅ User registration & login
# ✅ Search history & preferences
# ✅ Daily email job alerts (Flask-Mail + APScheduler)
# ✅ Fixed DB path issue and current_user context

from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import job_scraper
import os

# ------------------ APP CONFIG ------------------
app = Flask(__name__)
app.secret_key = "super_secret_key"

# --- Fix for SQLite path ---
BASEDIR = os.path.abspath(os.path.dirname(__file__))
DB_DIR = os.path.join(BASEDIR, "instance")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "users.db")
DB_URI = "sqlite:///" + DB_PATH.replace("\\", "/")

app.config["SQLALCHEMY_DATABASE_URI"] = DB_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# --- Email (Flask-Mail) setup ---
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")  # your gmail
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")  # your 16-char app password

db = SQLAlchemy(app)
mail = Mail(app)

print(f"[DB] Using database at: {DB_PATH}")

# ------------------ DATABASE MODELS ------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    email_opt_in = db.Column(db.Boolean, default=False)
    pref_role = db.Column(db.String(120))
    pref_location = db.Column(db.String(120))
    pref_keywords = db.Column(db.String(200))
    last_emailed = db.Column(db.DateTime)

class SearchHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    role = db.Column(db.String(120))
    location = db.Column(db.String(120))
    keywords = db.Column(db.String(200))
    searched_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    print("[DB] Tables ensured successfully.")

# ------------------ HELPERS ------------------

def get_current_user():
    """Return logged in user object (for templates)."""
    if "user_id" in session:
        return User.query.get(session["user_id"])
    return None

@app.context_processor
def inject_user():
    """Make current_user available to all templates."""
    return dict(current_user=get_current_user())

# ------------------ ROUTES ------------------

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"]
        password = generate_password_hash(request.form["password"])

        if User.query.filter_by(email=email).first():
            flash("Email already registered. Please log in.", "warning")
            return redirect(url_for("login"))

        new_user = User(email=email, password=password)
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            flash("Login successful!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("home"))

@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    user = get_current_user()
    if not user:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    history = (
        SearchHistory.query.filter_by(user_id=user.id)
        .order_by(SearchHistory.searched_at.desc())
        .limit(5)
        .all()
    )
    jobs = []

    if request.method == "POST":
        action = request.form.get("action")

        # --- Search jobs ---
        if action == "search":
            role = request.form["role"]
            location = request.form["location"]
            keywords = request.form.get("keywords", "").split(",")
            jobs = job_scraper.aggregate_search(role, location, keywords)

            db.session.add(SearchHistory(
                user_id=user.id,
                role=role,
                location=location,
                keywords=",".join(keywords),
            ))
            db.session.commit()
            flash(f"Found {len(jobs)} jobs!", "info")

        # --- Update preferences ---
        elif action == "prefs":
            user.email_opt_in = "email_opt_in" in request.form
            user.pref_role = request.form.get("pref_role")
            user.pref_location = request.form.get("pref_location")
            user.pref_keywords = request.form.get("pref_keywords")
            db.session.commit()
            flash("Preferences updated successfully!", "success")

    return render_template(
        "dashboard.html",
        history=history,
        jobs=jobs,
        email_opt_in=user.email_opt_in,
        pref_role=user.pref_role or "",
        pref_location=user.pref_location or "",
        pref_keywords=user.pref_keywords or "",
        last_emailed=user.last_emailed,
    )

# ------------------ EMAIL UPDATES ------------------

def send_updates():
    """Send daily job updates to users who opted in."""
    with app.app_context():
        users = User.query.filter_by(email_opt_in=True).all()
        for user in users:
            if not user.pref_role or not user.pref_location:
                continue

            keywords = (user.pref_keywords or "").split(",")
            jobs = job_scraper.aggregate_search(user.pref_role, user.pref_location, keywords)
            if not jobs:
                continue

            body = "Here are your latest job listings:\n\n"
            for j in jobs[:5]:
                body += f"{j.get('Title')} at {j.get('Company')} ({j.get('Location')})\n{j.get('Link')}\n\n"

            msg = Message(
                "Your Daily Job Updates - Job Finder Bot",
                sender=app.config["MAIL_USERNAME"],
                recipients=[user.email],
            )
            msg.body = body

            try:
                mail.send(msg)
                user.last_emailed = datetime.utcnow()
                db.session.commit()
                print(f"[EMAIL SENT] {user.email}")
            except Exception as e:
                print(f"[EMAIL FAILED] {user.email}: {e}")

# ------------------ SCHEDULER ------------------

scheduler = BackgroundScheduler()
scheduler.add_job(send_updates, "cron", hour=9, minute=0)
scheduler.start()
print("[Scheduler] Daily job email sender active at 9:00 AM")

# ------------------ MAIN ------------------

if __name__ == "__main__":
    app.run(debug=True)
@app.route("/search", methods=["POST"])
def search():
    user = get_current_user()
    if not user:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    role = request.form["role"]
    location = request.form["location"]
    keywords = request.form.get("keywords", "").split(",")
    jobs = job_scraper.aggregate_search(role, location, keywords)

    db.session.add(SearchHistory(
        user_id=user.id,
        role=role,
        location=location,
        keywords=",".join(keywords)
    ))
    db.session.commit()

    flash(f"Found {len(jobs)} jobs!", "info")
    return render_template("dashboard.html", jobs=jobs)
