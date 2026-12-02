from datetime import datetime, timezone
import json
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db, login_manager


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user", index=True)
    is_active_account = db.Column("is_active", db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    projects = db.relationship(
        "Project", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    saved_designs = db.relationship(
        "SavedDesign", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    favorites = db.relationship(
        "Favorite", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    activities = db.relationship(
        "UserActivity", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )

    @property
    def is_active(self):
        return self.is_active_account

    @is_active.setter
    def is_active(self, value):
        self.is_active_account = bool(value)

    @property
    def is_admin(self):
        return self.role == "admin"

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str):
    user = db.session.get(User, int(user_id))
    if user and user.is_active_account:
        return user
    return None


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_name = db.Column(db.String(160), nullable=False, default="Untitled Room Project")
    original_image = db.Column(db.String(255), nullable=False)
    final_image = db.Column(db.String(255), nullable=True)
    mask_image = db.Column(db.String(255), nullable=True)
    room_type = db.Column(db.String(80), nullable=False, default="Living Room", index=True)
    wall_selection_json = db.Column(db.Text, nullable=True, default="{}")
    active_color_name = db.Column(db.String(100), nullable=True)
    active_color_hex = db.Column(db.String(16), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", back_populates="projects")
    saved_designs = db.relationship(
        "SavedDesign", back_populates="project", cascade="all, delete-orphan", lazy="dynamic"
    )
    versions = db.relationship(
        "DesignVersion", back_populates="project", cascade="all, delete-orphan",
        order_by="DesignVersion.created_at.desc()", lazy="dynamic"
    )

    def get_wall_selection(self) -> dict:
        if not self.wall_selection_json:
            return {"regions": [], "imageWidth": 0, "imageHeight": 0}
        try:
            return json.loads(self.wall_selection_json)
        except json.JSONDecodeError:
            return {"regions": [], "imageWidth": 0, "imageHeight": 0}

    def set_wall_selection(self, data: dict) -> None:
        self.wall_selection_json = json.dumps(data)

    def __repr__(self) -> str:
        return f"<Project {self.id}: {self.project_name}>"


class PaintColor(db.Model):
    __tablename__ = "paint_colors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    hex_code = db.Column(db.String(10), nullable=False, index=True)
    rgb_value = db.Column(db.String(32), nullable=False)
    category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    suggested_room = db.Column(db.String(120), nullable=False, default="Living Room")
    finish = db.Column(db.String(40), nullable=False, default="Matte")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    favorites = db.relationship(
        "Favorite", back_populates="color", cascade="all, delete-orphan", lazy="dynamic"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "hex_code": self.hex_code,
            "rgb_value": self.rgb_value,
            "category": self.category,
            "description": self.description,
            "suggested_room": self.suggested_room,
            "finish": self.finish,
        }


class Pattern(db.Model):
    __tablename__ = "patterns"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False, index=True)
    image_filename = db.Column(db.String(255), nullable=False)
    scale = db.Column(db.Float, nullable=False, default=1.0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    favorites = db.relationship(
        "Favorite", back_populates="pattern", cascade="all, delete-orphan", lazy="dynamic"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "image_filename": self.image_filename,
            "scale": self.scale,
        }


class RoomTheme(db.Model):
    __tablename__ = "room_themes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    reference_image = db.Column(db.String(255), nullable=False)
    suggested_colors_json = db.Column(db.Text, nullable=False)
    recommended_room = db.Column(db.String(120), nullable=False, default="Living Room")
    style_tag = db.Column(db.String(80), nullable=False, default="Modern")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    def get_suggested_colors(self) -> list:
        try:
            return json.loads(self.suggested_colors_json)
        except json.JSONDecodeError:
            return []


class SavedDesign(db.Model):
    __tablename__ = "saved_designs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    design_name = db.Column(db.String(160), nullable=False)
    preview_image = db.Column(db.String(255), nullable=False)
    color_settings_json = db.Column(db.Text, nullable=False, default="{}")
    lighting_settings_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="saved_designs")
    project = db.relationship("Project", back_populates="saved_designs")

    def get_color_settings(self) -> dict:
        try:
            return json.loads(self.color_settings_json)
        except json.JSONDecodeError:
            return {}

    def get_lighting_settings(self) -> dict:
        try:
            return json.loads(self.lighting_settings_json)
        except json.JSONDecodeError:
            return {}


class Favorite(db.Model):
    __tablename__ = "favorites"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    color_id = db.Column(db.Integer, db.ForeignKey("paint_colors.id", ondelete="CASCADE"), nullable=True, index=True)
    pattern_id = db.Column(db.Integer, db.ForeignKey("patterns.id", ondelete="CASCADE"), nullable=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="favorites")
    color = db.relationship("PaintColor", back_populates="favorites")
    pattern = db.relationship("Pattern", back_populates="favorites")


class DesignVersion(db.Model):
    __tablename__ = "design_versions"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    version_name = db.Column(db.String(160), nullable=False)
    image_filename = db.Column(db.String(255), nullable=False)
    settings_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    project = db.relationship("Project", back_populates="versions")

    def get_settings(self) -> dict:
        try:
            return json.loads(self.settings_json)
        except json.JSONDecodeError:
            return {}


class UserActivity(db.Model):
    __tablename__ = "user_activities"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_type = db.Column(db.String(60), nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="activities")


def log_activity(user_id: int, activity_type: str, description: str) -> None:
    """Helper to persist a UserActivity record safely."""
    entry = UserActivity(
        user_id=user_id,
        activity_type=activity_type,
        description=description[:255],
    )
    db.session.add(entry)
