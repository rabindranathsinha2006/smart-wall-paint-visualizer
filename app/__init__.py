import os
from flask import Flask, flash, redirect, render_template, request, url_for
from config import Config
from app.extensions import csrf, db, login_manager
from app.seed import seed_database
from app.utils.asset_generator import generate_seamless_patterns, generate_showcase_images


def create_app(config_class=Config, generate_assets: bool = True) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    # Ensure required directories exist
    for folder in (
        app.config["INSTANCE_DIR"],
        app.config["ORIGINALS_DIR"],
        app.config["MASKS_DIR"],
        app.config["RENDERS_DIR"],
        app.config["PATTERNS_DIR"],
        app.config["IMAGES_DIR"],
    ):
        os.makedirs(folder, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Register blueprints
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    from app.projects.routes import projects_bp
    from app.visualizer.routes import visualizer_bp
    from app.admin.routes import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(visualizer_bp)
    app.register_blueprint(admin_bp)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    @app.errorhandler(413)
    def file_too_large(_err):
        flash(f"Uploaded file exceeds the maximum {app.config['MAX_UPLOAD_MB']} MB limit.", "danger")
        return redirect(request.referrer or url_for("projects.upload"))

    with app.app_context():
        db.create_all()
        if generate_assets:
            generate_seamless_patterns(app.config["PATTERNS_DIR"])
            generate_showcase_images(app.config["IMAGES_DIR"])
        seed_database()

    return app
