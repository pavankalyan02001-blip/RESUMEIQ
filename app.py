import os
import uuid
from pathlib import Path
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from werkzeug.utils import secure_filename
from resume_parser import extract_text
from analyzer import analyze_resume

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "resumeiq-local-change-before-deploy")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///resumeiq.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    plan = db.Column(db.String(20), nullable=False, default="free")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    analyses = db.relationship("ResumeAnalysis", backref="user", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class ResumeAnalysis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    grade = db.Column(db.String(40), nullable=False)
    word_count = db.Column(db.Integer, nullable=False)
    result_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

with app.app_context():
    db.create_all()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@app.route("/")
def home():
    return render_template("index.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, email and a password with at least 8 characters.")
        elif User.query.filter_by(email=email).first():
            flash("Email already registered.")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="signup")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        user = User.query.filter_by(email=request.form.get("email", "").strip().lower()).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.")
    return render_template("auth.html", mode="login")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    history = ResumeAnalysis.query.filter_by(user_id=current_user.id).order_by(ResumeAnalysis.created_at.desc()).limit(20).all()
    return render_template("dashboard.html", history=history)

@app.route("/plans")
def plans():
    return render_template("plans.html")

@app.route("/analyze", methods=["POST"])
def analyze():
    uploaded = request.files.get("resume")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Please upload a PDF or DOCX resume."}), 400
    filename = secure_filename(uploaded.filename)
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Only PDF and DOCX files are supported."}), 400

    if current_user.is_authenticated:
        limit = 3 if current_user.plan == "free" else 100
        used = ResumeAnalysis.query.filter_by(user_id=current_user.id).count()
        if used >= limit:
            return jsonify({"error": "Plan limit reached. View plans to upgrade."}), 429

    temp_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{extension}"
    try:
        uploaded.save(temp_path)
        resume_text = extract_text(temp_path)
        if not resume_text.strip():
            return jsonify({"error": "Could not extract text. Upload a text-based resume."}), 400
        result = analyze_resume(resume_text, request.form.get("job_desc", ""))
        if current_user.is_authenticated:
            record = ResumeAnalysis(
                user_id=current_user.id, filename=filename,
                score=int(result.get("score", 0)),
                grade=str(result.get("grade", "N/A")),
                word_count=int(result.get("word_count", 0)),
                result_json=result
            )
            db.session.add(record)
            db.session.commit()
            result["analysis_id"] = record.id
        return jsonify(result)
    except Exception:
        app.logger.exception("Resume analysis failed")
        return jsonify({"error": "Resume analysis failed. Check the file and try again."}), 500
    finally:
        temp_path.unlink(missing_ok=True)

@app.route("/report/<int:analysis_id>")
@login_required
def download_report(analysis_id):
    record = ResumeAnalysis.query.filter_by(
        id=analysis_id, user_id=current_user.id
    ).first_or_404()

    result = record.result_json or {}
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y = height - 55

    pdf.setTitle("RESUMEIQ Analysis Report")
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(45, y, "RESUMEIQ")
    y -= 28
    pdf.setFont("Helvetica", 12)
    pdf.drawString(45, y, "ATS Resume Analysis Report")
    y -= 35

    def section(title):
        nonlocal y
        if y < 85:
            pdf.showPage()
            y = height - 55
        pdf.setFont("Helvetica-Bold", 13)
        pdf.drawString(45, y, title)
        y -= 22

    def line(text):
        nonlocal y
        text = str(text)
        pdf.setFont("Helvetica", 10)
        chunks = [text[i:i+95] for i in range(0, len(text), 95)] or [""]
        for chunk in chunks:
            if y < 55:
                pdf.showPage()
                y = height - 55
                pdf.setFont("Helvetica", 10)
            pdf.drawString(50, y, chunk.encode("latin-1", "replace").decode("latin-1"))
            y -= 16

    section("Resume Details")
    line(f"File: {record.filename}")
    line(f"Date: {record.created_at.strftime('%d %b %Y')}")
    line(f"Word count: {record.word_count}")

    section("ATS-style Score")
    line(f"Score: {record.score}/100")
    line(f"Grade: {record.grade}")

    section("Resume Sections Detected")
    for item in result.get("sections_found", []):
        line("- " + item)

    section("Skills Found")
    for item in result.get("skills_found", []):
        line("- " + item)

    section("Missing Job Description Skills")
    missing = result.get("missing_skills", [])
    for item in missing:
        line("- " + item)
    if not missing:
        line("No matched missing skills detected.")

    section("Recommendations")
    for item in result.get("tips", []):
        line("- " + item)

    pdf.save()
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"resumeiq-report-{record.id}.pdf",
        mimetype="application/pdf"
    )


@app.errorhandler(413)
def too_large(error):
    return jsonify({"error": "File too large. Maximum size is 5 MB."}), 413

if __name__ == "__main__":
    app.run(debug=True, port=5000)
