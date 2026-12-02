from collections import Counter
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from app.extensions import db
from app.models import PaintColor, Pattern, Project, SavedDesign, User, log_activity
from app.services.image_service import validate_and_save_pattern_upload
from app.utils.decorators import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

COLOR_CATEGORIES = [
    "Elegant Whites",
    "Warm Neutrals",
    "Earthy Colours",
    "Ocean Blues",
    "Nature Greens",
    "Soft Pastels",
    "Luxury Dark Shades",
    "Modern Greys",
    "Romantic Pinks",
    "Bold Accent Colours",
]

PATTERN_CATEGORIES = [
    "Floral",
    "Geometric",
    "Abstract",
    "Brick",
    "Marble",
    "Wood",
    "Concrete",
    "Minimalist",
    "Nature",
    "Luxury Patterns",
]

FINISH_OPTIONS = ["Matte", "Satin", "Glossy"]


def _parse_hex_to_rgb(hex_code: str) -> tuple[str, str]:
    cleaned = hex_code.strip().upper()
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    if len(cleaned) != 7:
        raise ValueError("HEX code must be 6 hex characters (e.g. #9CAF88).")
    try:
        r = int(cleaned[1:3], 16)
        g = int(cleaned[3:5], 16)
        b = int(cleaned[5:7], 16)
    except ValueError as exc:
        raise ValueError("HEX code contains invalid characters.") from exc
    return cleaned, f"rgb({r}, {g}, {b})"


@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    total_users = User.query.count()
    total_projects = Project.query.count()
    uploaded_images = Project.query.filter(Project.original_image.isnot(None)).count()
    saved_designs_count = SavedDesign.query.count()
    available_colors = PaintColor.query.count()
    available_patterns = Pattern.query.count()

    # Real DB analytics for Chart.js
    # 1. User registrations by month/day label
    user_dates = [u.created_at.strftime("%Y-%m-%d") for u in User.query.order_by(User.created_at).all()]
    reg_counts = Counter(user_dates)
    reg_labels = list(reg_counts.keys())[-14:]
    reg_values = [reg_counts[d] for d in reg_labels]

    # 2. Project creation trends by date
    proj_dates = [p.created_at.strftime("%Y-%m-%d") for p in Project.query.order_by(Project.created_at).all()]
    proj_counts = Counter(proj_dates)
    proj_labels = list(proj_counts.keys())[-14:]
    proj_values = [proj_counts[d] for d in proj_labels]

    # 3. Most popular room types
    room_rows = (
        db.session.query(Project.room_type, func.count(Project.id))
        .group_by(Project.room_type)
        .order_by(func.count(Project.id).desc())
        .all()
    )
    room_labels = [r[0] for r in room_rows]
    room_values = [r[1] for r in room_rows]

    # 4. Most popular colours (from Projects active_color_name & SavedDesign color_settings_json)
    color_counter = Counter()
    for p in Project.query.filter(Project.active_color_name.isnot(None)).all():
        color_counter[p.active_color_name] += 1
    for sd in SavedDesign.query.all():
        cs = sd.get_color_settings()
        cname = cs.get("colorName")
        if cname:
            color_counter[cname] += 1
    top_colors = color_counter.most_common(6)
    color_labels = [c[0] for c in top_colors]
    color_values = [c[1] for c in top_colors]

    # 5. Most used patterns (from SavedDesign color_settings_json patternName)
    pattern_counter = Counter()
    for sd in SavedDesign.query.all():
        cs = sd.get_color_settings()
        pname = cs.get("patternName")
        if pname:
            pattern_counter[pname] += 1
    top_patterns = pattern_counter.most_common(6)
    pattern_labels = [p[0] for p in top_patterns]
    pattern_values = [p[1] for p in top_patterns]

    return render_template(
        "admin/dashboard.html",
        stats={
            "total_users": total_users,
            "total_projects": total_projects,
            "uploaded_images": uploaded_images,
            "saved_designs": saved_designs_count,
            "available_colors": available_colors,
            "available_patterns": available_patterns,
        },
        charts={
            "reg_labels": reg_labels,
            "reg_values": reg_values,
            "proj_labels": proj_labels,
            "proj_values": proj_values,
            "room_labels": room_labels,
            "room_values": room_values,
            "color_labels": color_labels,
            "color_values": color_values,
            "pattern_labels": pattern_labels,
            "pattern_values": pattern_values,
        },
    )


@admin_bp.route("/colors", methods=["GET", "POST"])
@login_required
@admin_required
def manage_colors():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            name = request.form.get("name", "").strip()
            hex_raw = request.form.get("hex_code", "")
            category = request.form.get("category", "Warm Neutrals")
            finish = request.form.get("finish", "Matte")
            suggested_room = request.form.get("suggested_room", "Living Room")
            description = request.form.get("description", "").strip()

            try:
                if len(name) < 2:
                    raise ValueError("Colour name must be at least 2 characters.")
                if PaintColor.query.filter_by(name=name).first():
                    raise ValueError(f"A colour named '{name}' already exists.")
                hex_code, rgb_val = _parse_hex_to_rgb(hex_raw)
                new_color = PaintColor(
                    name=name,
                    hex_code=hex_code,
                    rgb_value=rgb_val,
                    category=category,
                    finish=finish,
                    suggested_room=suggested_room,
                    description=description or f"Curated {category.lower()} paint shade.",
                )
                db.session.add(new_color)
                log_activity(current_user.id, "admin_color_added", f"Added paint colour '{name}' ({hex_code}).")
                db.session.commit()
                flash(f"Added paint colour '{name}'.", "success")
            except ValueError as err:
                flash(str(err), "danger")

        elif action == "edit":
            color_id = request.form.get("color_id", type=int)
            color = db.session.get(PaintColor, color_id) if color_id else None
            if not color:
                flash("Paint colour not found.", "danger")
            else:
                try:
                    hex_code, rgb_val = _parse_hex_to_rgb(request.form.get("hex_code", color.hex_code))
                    color.name = request.form.get("name", color.name).strip()
                    color.hex_code = hex_code
                    color.rgb_value = rgb_val
                    color.category = request.form.get("category", color.category)
                    color.finish = request.form.get("finish", color.finish)
                    color.suggested_room = request.form.get("suggested_room", color.suggested_room)
                    color.description = request.form.get("description", color.description).strip()
                    log_activity(current_user.id, "admin_color_updated", f"Updated paint colour '{color.name}'.")
                    db.session.commit()
                    flash(f"Updated '{color.name}'.", "success")
                except ValueError as err:
                    flash(str(err), "danger")

        elif action == "delete":
            color_id = request.form.get("color_id", type=int)
            color = db.session.get(PaintColor, color_id) if color_id else None
            if color:
                cname = color.name
                db.session.delete(color)
                log_activity(current_user.id, "admin_color_deleted", f"Deleted paint colour '{cname}'.")
                db.session.commit()
                flash(f"Deleted paint colour '{cname}'.", "info")

        return redirect(url_for("admin.manage_colors"))

    colors = PaintColor.query.order_by(PaintColor.category, PaintColor.name).all()
    return render_template(
        "admin/colors.html",
        colors=colors,
        categories=COLOR_CATEGORIES,
        finishes=FINISH_OPTIONS,
    )


@admin_bp.route("/patterns", methods=["GET", "POST"])
@login_required
@admin_required
def manage_patterns():
    if request.method == "POST":
        action = request.form.get("action", "create")
        if action == "create":
            name = request.form.get("name", "").strip()
            category = request.form.get("category", "Minimalist")
            description = request.form.get("description", "").strip()
            scale = float(request.form.get("scale", 1.0) or 1.0)
            file_storage = request.files.get("pattern_image")

            try:
                if len(name) < 2:
                    raise ValueError("Pattern name must be at least 2 characters.")
                if Pattern.query.filter_by(name=name).first():
                    raise ValueError(f"Pattern '{name}' already exists.")
                filename = validate_and_save_pattern_upload(file_storage)
                db.session.add(
                    Pattern(
                        name=name,
                        category=category,
                        description=description or f"Seamless {category.lower()} wallpaper texture.",
                        image_filename=filename,
                        scale=max(0.25, min(3.0, scale)),
                    )
                )
                log_activity(current_user.id, "admin_pattern_added", f"Added wallpaper pattern '{name}'.")
                db.session.commit()
                flash(f"Added wallpaper pattern '{name}'.", "success")
            except ValueError as err:
                flash(str(err), "danger")

        elif action == "edit":
            pattern_id = request.form.get("pattern_id", type=int)
            pattern = db.session.get(Pattern, pattern_id) if pattern_id else None
            if not pattern:
                flash("Pattern not found.", "danger")
            else:
                pattern.name = request.form.get("name", pattern.name).strip()
                pattern.category = request.form.get("category", pattern.category)
                pattern.description = request.form.get("description", pattern.description).strip()
                pattern.scale = max(0.25, min(3.0, float(request.form.get("scale", pattern.scale) or 1.0)))
                file_storage = request.files.get("pattern_image")
                if file_storage and file_storage.filename:
                    try:
                        pattern.image_filename = validate_and_save_pattern_upload(file_storage)
                    except ValueError as err:
                        flash(str(err), "danger")
                        return redirect(url_for("admin.manage_patterns"))
                log_activity(current_user.id, "admin_pattern_updated", f"Updated pattern '{pattern.name}'.")
                db.session.commit()
                flash(f"Updated pattern '{pattern.name}'.", "success")

        elif action == "delete":
            pattern_id = request.form.get("pattern_id", type=int)
            pattern = db.session.get(Pattern, pattern_id) if pattern_id else None
            if pattern:
                pname = pattern.name
                db.session.delete(pattern)
                log_activity(current_user.id, "admin_pattern_deleted", f"Deleted pattern '{pname}'.")
                db.session.commit()
                flash(f"Deleted pattern '{pname}'.", "info")

        return redirect(url_for("admin.manage_patterns"))

    patterns = Pattern.query.order_by(Pattern.category, Pattern.name).all()
    return render_template(
        "admin/patterns.html",
        patterns=patterns,
        categories=PATTERN_CATEGORIES,
    )


@admin_bp.route("/users", methods=["GET", "POST"])
@login_required
@admin_required
def manage_users():
    if request.method == "POST":
        user_id = request.form.get("user_id", type=int)
        action = request.form.get("action")
        user = db.session.get(User, user_id) if user_id else None
        if not user:
            abort(404)

        if user.id == current_user.id:
            flash("You cannot deactivate your own administrator account.", "warning")
            return redirect(url_for("admin.manage_users"))

        if action == "toggle_active":
            user.is_active_account = not user.is_active_account
            state_label = "activated" if user.is_active_account else "deactivated"
            log_activity(current_user.id, "admin_user_status", f"{state_label.title()} user {user.email}.")
            db.session.commit()
            flash(f"User {user.full_name} has been {state_label}.", "success")

        return redirect(url_for("admin.manage_users"))

    users_with_counts = (
        db.session.query(User, func.count(Project.id).label("project_count"))
        .outerjoin(Project, Project.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .all()
    )
    return render_template("admin/users.html", users_with_counts=users_with_counts)
