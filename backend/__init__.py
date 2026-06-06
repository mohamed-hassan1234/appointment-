from flask import Flask, render_template

from .config import Config
from .extensions import cors, db, jwt, mail, migrate, socketio


def create_app(config_class=Config):
    app = Flask(
        __name__,
        static_folder="../frontend/assets",
        static_url_path="/assets",
        template_folder="../frontend/pages",
    )
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    mail.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    if socketio:
        socketio.init_app(app, cors_allowed_origins=app.config["CORS_ORIGINS"])

    from .routes.admin import admin_bp
    from .routes.appointments import appointments_bp
    from .routes.auth import auth_bp
    from .routes.case_discussions import case_discussions_bp
    from .routes.doctors import doctors_bp
    from .routes.notifications import notifications_bp
    from .routes.patients import patients_bp
    from .routes.payments import payments_bp
    from .routes.reports import reports_bp
    from .routes.video import video_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(doctors_bp)
    app.register_blueprint(patients_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(case_discussions_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(video_bp)

    from .schema import ensure_runtime_schema
    from .realtime import register_socket_events

    ensure_runtime_schema(app)
    if socketio:
        register_socket_events(socketio)

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
        return response

    @app.errorhandler(404)
    def not_found(_):
        if "/api/" in request_path():
            return {"message": "Resource not found"}, 404
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(_):
        db.session.rollback()
        return {"message": "Internal server error"}, 500

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    @app.get("/about")
    def about():
        return render_template("about.html")

    @app.get("/services")
    def services():
        return render_template("services.html")

    @app.get("/doctors")
    def doctors_page():
        return render_template("doctors.html")

    @app.get("/contact")
    def contact():
        return render_template("contact.html")

    @app.get("/faq")
    def faq():
        return render_template("faq.html")

    @app.get("/login")
    def login():
        return render_template("login.html")

    @app.get("/signup")
    def signup():
        return render_template("signup.html")

    @app.get("/forgot-password")
    def forgot_password():
        return render_template("forgot-password.html")

    @app.get("/reset-password")
    def reset_password():
        return render_template("reset-password.html")

    @app.get("/dashboard/<role>")
    def dashboard(role):
        if role not in {"admin", "doctor", "patient"}:
            return render_template("404.html"), 404
        return render_template(f"dashboard-{role}.html")

    @app.get("/appointment/<int:appointment_id>")
    def appointment_page(appointment_id):
        return render_template("detail.html", page_type="appointment", item_id=appointment_id)

    @app.get("/payment/<int:payment_id>")
    def payment_page(payment_id):
        return render_template("detail.html", page_type="payment", item_id=payment_id)

    @app.get("/report/<int:report_id>")
    def report_page(report_id):
        return render_template("detail.html", page_type="report", item_id=report_id)

    @app.get("/profile/<role>/<int:item_id>")
    def profile_page(role, item_id):
        if role not in {"doctor", "patient"}:
            return render_template("404.html"), 404
        return render_template("detail.html", page_type=f"{role}-profile", item_id=item_id)

    @app.get("/video-call/<meeting_id>")
    def video_call_page(meeting_id):
        return render_template("video-call.html", meeting_id=meeting_id)

    @app.cli.command("init-db")
    def init_db():
        from .seed import seed_demo_data

        db.create_all()
        seed_demo_data()
        print("Database initialized with demo data.")

    return app


def request_path():
    from flask import request

    return request.path
