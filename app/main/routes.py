from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from app.extensions import db
from app.models import (
    DesignVersion,
    Favorite,
    PaintColor,
    Pattern,
    Project,
    RoomTheme,
    SavedDesign,
    UserActivity,
    log_activity,
)
from app.services.recommendation_service import get_smart_recommendations

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    trending_names = [
        "Sage Green",
        "Terracotta",
        "Warm Beige",
        "Charcoal Grey",
        "Dusty Rose",
        "Ocean Breeze",
        "Ivory White",
        "Soft Gold",
    ]
    trending_colors = PaintColor.query.filter(PaintColor.name.in_(trending_names)).all()
    if len(trending_colors) < 6:
        trending_colors = PaintColor.query.limit(8).all()

    themes = RoomTheme.query.limit(6).all()
    patterns = Pattern.query.limit(4).all()
    color_count = PaintColor.query.count()
    theme_count = RoomTheme.query.count()

    return render_template(
        "index.html",
        trending_colors=trending_colors,
        themes=themes,
        patterns=patterns,
        color_count=color_count,
        theme_count=theme_count,
    )


@main_bp.route("/explore-colours")
def explore_colours():
    category = request.args.get("category", "All")
    search = request.args.get("q", "").strip()

    query = PaintColor.query
    if category and category != "All":
        query = query.filter_by(category=category)
    if search:
        query = query.filter(
            db.or_(
                PaintColor.name.ilike(f"%{search}%"),
                PaintColor.description.ilike(f"%{search}%"),
                PaintColor.hex_code.ilike(f"%{search}%"),
            )
        )

    colors = query.order_by(PaintColor.category, PaintColor.name).all()
    categories = [
        row[0]
        for row in db.session.query(PaintColor.category).distinct().order_by(PaintColor.category).all()
    ]

    fav_color_ids = set()
    user_projects = []
    if current_user.is_authenticated:
        fav_color_ids = {
            f.color_id
            for f in Favorite.query.filter_by(user_id=current_user.id).filter(Favorite.color_id.isnot(None)).all()
        }
        user_projects = (
            Project.query.filter_by(user_id=current_user.id)
            .order_by(Project.updated_at.desc())
            .all()
        )

    return render_template(
        "explore_colours.html",
        colors=colors,
        categories=categories,
        selected_category=category,
        search_query=search,
        fav_color_ids=fav_color_ids,
        user_projects=user_projects,
    )


@main_bp.route("/design-gallery")
def design_gallery():
    themes = RoomTheme.query.order_by(RoomTheme.id).all()
    patterns = Pattern.query.order_by(Pattern.category, Pattern.name).all()
    user_projects = []
    if current_user.is_authenticated:
        user_projects = (
            Project.query.filter_by(user_id=current_user.id)
            .order_by(Project.updated_at.desc())
            .all()
        )
    return render_template(
        "design_gallery.html",
        themes=themes,
        patterns=patterns,
        user_projects=user_projects,
    )


@main_bp.route("/dashboard")
@login_required
def dashboard():
    projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    saved_designs = (
        SavedDesign.query.filter_by(user_id=current_user.id)
        .order_by(SavedDesign.created_at.desc())
        .limit(6)
        .all()
    )
    fav_colors = (
        db.session.query(PaintColor)
        .join(Favorite, Favorite.color_id == PaintColor.id)
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    fav_patterns = (
        db.session.query(Pattern)
        .join(Favorite, Favorite.pattern_id == Pattern.id)
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    activities = (
        UserActivity.query.filter_by(user_id=current_user.id)
        .order_by(UserActivity.created_at.desc())
        .limit(8)
        .all()
    )
    design_versions = (
        DesignVersion.query.join(Project, DesignVersion.project_id == Project.id)
        .filter(Project.user_id == current_user.id)
        .order_by(DesignVersion.created_at.desc())
        .limit(6)
        .all()
    )

    total_projects = len(projects)
    total_saved = SavedDesign.query.filter_by(user_id=current_user.id).count()
    total_favs = Favorite.query.filter_by(user_id=current_user.id).count()
    total_activities = UserActivity.query.filter_by(user_id=current_user.id).count()

    # Smart recommendations tailored to user's latest project room type or Living Room
    latest_room = projects[0].room_type if projects else "Living Room"
    recommendations = get_smart_recommendations(
        room_type=latest_room, style="Minimalist", mood="Calm", preference="Neutral"
    )
    recent_patterns = fav_patterns[:4] if fav_patterns else Pattern.query.limit(4).all()

    return render_template(
        "dashboard/index.html",
        projects=projects[:6],
        all_projects=projects,
        saved_designs=saved_designs,
        fav_colors=fav_colors,
        recent_patterns=recent_patterns,
        activities=activities,
        design_versions=design_versions,
        recommendations=recommendations,
        stats={
            "total_projects": total_projects,
            "saved_designs": total_saved,
            "favourite_colours": total_favs,
            "recent_activities": total_activities,
        },
    )


@main_bp.route("/favourites")
@login_required
def favourites():
    fav_colors = (
        db.session.query(PaintColor)
        .join(Favorite, Favorite.color_id == PaintColor.id)
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    fav_patterns = (
        db.session.query(Pattern)
        .join(Favorite, Favorite.pattern_id == Pattern.id)
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
        .all()
    )
    saved_designs = (
        SavedDesign.query.filter_by(user_id=current_user.id)
        .order_by(SavedDesign.created_at.desc())
        .all()
    )
    user_projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return render_template(
        "dashboard/favourites.html",
        fav_colors=fav_colors,
        fav_patterns=fav_patterns,
        saved_designs=saved_designs,
        user_projects=user_projects,
    )


@main_bp.route("/api/favorites/toggle", methods=["POST"])
@login_required
def toggle_favorite():
    data = request.get_json(silent=True) or {}
    color_id = data.get("color_id")
    pattern_id = data.get("pattern_id")

    if not color_id and not pattern_id:
        return jsonify({"ok": False, "error": "Specify color_id or pattern_id."}), 400

    if color_id:
        color = db.session.get(PaintColor, int(color_id))
        if not color:
            return jsonify({"ok": False, "error": "Colour not found."}), 404
        existing = Favorite.query.filter_by(user_id=current_user.id, color_id=color.id).first()
        if existing:
            db.session.delete(existing)
            log_activity(current_user.id, "favorite_removed", f"Removed {color.name} from favourite colours.")
            db.session.commit()
            return jsonify({"ok": True, "favorited": False, "label": color.name})
        db.session.add(Favorite(user_id=current_user.id, color_id=color.id))
        log_activity(current_user.id, "favorite_added", f"Saved {color.name} ({color.hex_code}) to favourites.")
        db.session.commit()
        return jsonify({"ok": True, "favorited": True, "label": color.name})

    pattern = db.session.get(Pattern, int(pattern_id))
    if not pattern:
        return jsonify({"ok": False, "error": "Pattern not found."}), 404
    existing = Favorite.query.filter_by(user_id=current_user.id, pattern_id=pattern.id).first()
    if existing:
        db.session.delete(existing)
        log_activity(current_user.id, "favorite_removed", f"Removed pattern '{pattern.name}' from favourites.")
        db.session.commit()
        return jsonify({"ok": True, "favorited": False, "label": pattern.name})
    db.session.add(Favorite(user_id=current_user.id, pattern_id=pattern.id))
    log_activity(current_user.id, "favorite_added", f"Saved pattern '{pattern.name}' to favourites.")
    db.session.commit()
    return jsonify({"ok": True, "favorited": True, "label": pattern.name})


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action", "update_profile")
        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            if len(full_name) < 2:
                flash("Full name must be at least 2 characters.", "danger")
            else:
                current_user.full_name = full_name
                log_activity(current_user.id, "profile_updated", "Updated studio profile details.")
                db.session.commit()
                flash("Profile updated successfully.", "success")
        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 8:
                flash("New password must be at least 8 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New password confirmation does not match.", "danger")
            else:
                current_user.set_password(new_pw)
                log_activity(current_user.id, "password_changed", "Updated account password.")
                db.session.commit()
                flash("Password changed successfully.", "success")
        return redirect(url_for("main.profile"))

    return render_template("dashboard/profile.html")
