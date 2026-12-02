import json
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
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
    log_activity,
)
from app.services.harmony_service import generate_harmonies
from app.services.image_service import safe_delete_private_file, save_data_url_png
from app.services.paint_calculator import calculate_paint_quantity
from app.services.recommendation_service import get_smart_recommendations

visualizer_bp = Blueprint("visualizer", __name__)


def _get_owned_project(project_id: int) -> Project:
    project = db.session.get(Project, project_id)
    if not project:
        abort(404)
    if project.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return project


@visualizer_bp.route("/visualizer/<int:project_id>/wall-editor")
@login_required
def wall_editor(project_id: int):
    project = _get_owned_project(project_id)
    selection_data = project.get_wall_selection()
    return render_template(
        "studio/wall_editor.html",
        project=project,
        selection_data=selection_data,
    )


@visualizer_bp.route("/visualizer/<int:project_id>/save-selection", methods=["POST"])
@login_required
def save_selection(project_id: int):
    project = _get_owned_project(project_id)
    payload = request.get_json(silent=True) or {}

    selection = payload.get("selection")
    mask_data_url = payload.get("mask_data_url")

    if not isinstance(selection, dict):
        return jsonify({"ok": False, "error": "Invalid wall selection data."}), 400

    if mask_data_url:
        try:
            old_mask = project.mask_image
            new_mask = save_data_url_png(
                mask_data_url,
                current_app.config["MASKS_DIR"],
                prefix=f"mask_p{project.id}",
            )
            project.mask_image = new_mask
            if old_mask and old_mask != new_mask:
                safe_delete_private_file(current_app.config["MASKS_DIR"], old_mask)
        except ValueError as err:
            return jsonify({"ok": False, "error": str(err)}), 400

    project.set_wall_selection(selection)
    region_count = len(selection.get("regions", []))
    log_activity(
        current_user.id,
        "wall_selected",
        f"Saved {region_count} wall region(s) for '{project.project_name}'.",
    )
    db.session.commit()

    return jsonify(
        {
            "ok": True,
            "region_count": region_count,
            "next_url": url_for("visualizer.color_studio", project_id=project.id),
        }
    )


@visualizer_bp.route("/visualizer/<int:project_id>/color-studio")
@login_required
def color_studio(project_id: int):
    project = _get_owned_project(project_id)
    colors = PaintColor.query.order_by(PaintColor.category, PaintColor.name).all()
    categories = [
        r[0] for r in db.session.query(PaintColor.category).distinct().order_by(PaintColor.category).all()
    ]
    patterns = Pattern.query.order_by(Pattern.category, Pattern.name).all()
    themes = RoomTheme.query.order_by(RoomTheme.id).all()
    fav_color_ids = [
        f.color_id
        for f in Favorite.query.filter_by(user_id=current_user.id).filter(Favorite.color_id.isnot(None)).all()
    ]

    # Pre-load settings from theme, recommendation, color query, or restored version
    initial_state = {
        "colorHex": request.args.get("color_hex") or project.active_color_hex or "#9CAF88",
        "colorName": request.args.get("color_name") or project.active_color_name or "Sage Green",
        "finish": request.args.get("finish") or "Matte",
        "lighting": request.args.get("lighting") or "Natural Daylight",
        "patternId": request.args.get("pattern_id", type=int),
        "regionColors": {},
    }

    theme_id = request.args.get("theme_id", type=int)
    if theme_id:
        theme = db.session.get(RoomTheme, theme_id)
        if theme:
            cols = theme.get_suggested_colors()
            if cols:
                initial_state["colorHex"] = cols[0]["hex"]
                initial_state["colorName"] = cols[0]["name"]
                initial_state["themeColors"] = cols
                initial_state["themeName"] = theme.name

    restored_id = request.args.get("restored_version", type=int)
    if restored_id:
        ver = db.session.get(DesignVersion, restored_id)
        if ver and ver.project_id == project.id:
            st = ver.get_settings()
            initial_state.update(st)

    # Otherwise load latest saved design settings if available and no explicit override
    if not any(k in request.args for k in ("color_hex", "theme_id", "pattern_id", "restored_version")):
        latest_design = (
            SavedDesign.query.filter_by(project_id=project.id)
            .order_by(SavedDesign.created_at.desc())
            .first()
        )
        if latest_design:
            cs = latest_design.get_color_settings()
            ls = latest_design.get_lighting_settings()
            initial_state.update(cs)
            if ls.get("lighting"):
                initial_state["lighting"] = ls["lighting"]

    return render_template(
        "studio/color_studio.html",
        project=project,
        colors=colors,
        categories=categories,
        patterns=patterns,
        themes=themes,
        fav_color_ids=fav_color_ids,
        selection_data=project.get_wall_selection(),
        initial_state=initial_state,
    )


@visualizer_bp.route("/visualizer/<int:project_id>/save-design", methods=["POST"])
@login_required
def save_design(project_id: int):
    project = _get_owned_project(project_id)
    payload = request.get_json(silent=True) or {}

    render_data_url = payload.get("render_data_url")
    design_name = (payload.get("design_name") or "").strip() or f"{project.project_name} Variation"
    color_settings = payload.get("color_settings") or {}
    lighting_settings = payload.get("lighting_settings") or {}

    if not render_data_url:
        return jsonify({"ok": False, "error": "Rendered canvas image is required."}), 400

    try:
        render_filename = save_data_url_png(
            render_data_url,
            current_app.config["RENDERS_DIR"],
            prefix=f"render_p{project.id}",
        )
    except ValueError as err:
        return jsonify({"ok": False, "error": str(err)}), 400

    project.final_image = render_filename
    project.active_color_name = color_settings.get("colorName") or project.active_color_name
    project.active_color_hex = color_settings.get("colorHex") or project.active_color_hex

    saved_design = SavedDesign(
        user_id=current_user.id,
        project_id=project.id,
        design_name=design_name[:160],
        preview_image=render_filename,
        color_settings_json=json.dumps(color_settings),
        lighting_settings_json=json.dumps(lighting_settings),
    )
    db.session.add(saved_design)

    version_count = project.versions.count() + 1
    version_snapshot = DesignVersion(
        project_id=project.id,
        version_name=f"v{version_count} — {design_name}"[:160],
        image_filename=render_filename,
        settings_json=json.dumps(
            {
                **color_settings,
                **lighting_settings,
                "active_color_name": project.active_color_name,
                "active_color_hex": project.active_color_hex,
                "wall_selection": project.get_wall_selection(),
            }
        ),
    )
    db.session.add(version_snapshot)

    log_activity(
        current_user.id,
        "design_saved",
        f"Saved design '{design_name}' for '{project.project_name}'.",
    )
    db.session.commit()

    return jsonify(
        {
            "ok": True,
            "design_id": saved_design.id,
            "version_id": version_snapshot.id,
            "comparison_url": url_for("visualizer.comparison", project_id=project.id),
            "render_url": url_for(
                "projects.serve_private_media",
                kind="render",
                project_id=project.id,
                filename=render_filename,
            ),
        }
    )


@visualizer_bp.route("/visualizer/<int:project_id>/lighting")
@login_required
def lighting_studio(project_id: int):
    project = _get_owned_project(project_id)
    colors = PaintColor.query.order_by(PaintColor.name).all()
    return render_template(
        "studio/lighting.html",
        project=project,
        colors=colors,
        selection_data=project.get_wall_selection(),
    )


@visualizer_bp.route("/visualizer/<int:project_id>/wallpaper")
@login_required
def wallpaper_studio(project_id: int):
    project = _get_owned_project(project_id)
    patterns = Pattern.query.order_by(Pattern.category, Pattern.name).all()
    fav_pattern_ids = [
        f.pattern_id
        for f in Favorite.query.filter_by(user_id=current_user.id).filter(Favorite.pattern_id.isnot(None)).all()
    ]
    return render_template(
        "studio/wallpaper.html",
        project=project,
        patterns=patterns,
        fav_pattern_ids=fav_pattern_ids,
        selection_data=project.get_wall_selection(),
    )


@visualizer_bp.route("/visualizer/<int:project_id>/comparison")
@login_required
def comparison(project_id: int):
    project = _get_owned_project(project_id)
    saved_designs = (
        SavedDesign.query.filter_by(project_id=project.id)
        .order_by(SavedDesign.created_at.desc())
        .all()
    )
    colors = PaintColor.query.order_by(PaintColor.name).all()
    return render_template(
        "studio/comparison.html",
        project=project,
        saved_designs=saved_designs,
        colors=colors,
        selection_data=project.get_wall_selection(),
    )


@visualizer_bp.route("/visualizer/recommendations", methods=["GET", "POST"])
@login_required
def recommendations():
    room_type = request.values.get("room_type", "Bedroom")
    style = request.values.get("style", "Minimalist")
    mood = request.values.get("mood", "Calm")
    preference = request.values.get("preference", "Neutral")

    result = get_smart_recommendations(room_type, style, mood, preference)
    user_projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return render_template(
        "studio/recommendations.html",
        result=result,
        user_projects=user_projects,
    )


@visualizer_bp.route("/visualizer/api/recommendations", methods=["GET", "POST"])
@login_required
def api_recommendations():
    data = request.get_json(silent=True) if request.method == "POST" else request.args
    data = data or {}
    result = get_smart_recommendations(
        room_type=data.get("room_type", "Living Room"),
        style=data.get("style", "Minimalist"),
        mood=data.get("mood", "Calm"),
        preference=data.get("preference", "Neutral"),
    )
    return jsonify({"ok": True, **result})


@visualizer_bp.route("/visualizer/api/harmony")
@login_required
def api_harmony():
    base_hex = request.args.get("hex", "#9CAF88")
    return jsonify({"ok": True, **generate_harmonies(base_hex)})


@visualizer_bp.route("/visualizer/themes")
@login_required
def themes_library():
    themes = RoomTheme.query.order_by(RoomTheme.id).all()
    user_projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return render_template(
        "studio/themes.html",
        themes=themes,
        user_projects=user_projects,
    )


@visualizer_bp.route("/visualizer/apply-theme/<int:theme_id>", methods=["POST"])
@login_required
def apply_theme(theme_id: int):
    theme = db.session.get(RoomTheme, theme_id)
    if not theme:
        abort(404)
    project_id = request.form.get("project_id", type=int)
    if not project_id:
        latest = (
            Project.query.filter_by(user_id=current_user.id)
            .order_by(Project.updated_at.desc())
            .first()
        )
        if not latest:
            flash("Please upload or open a room project first to apply this theme.", "warning")
            return redirect(url_for("projects.upload"))
        project_id = latest.id

    project = _get_owned_project(project_id)
    log_activity(current_user.id, "theme_applied", f"Applied '{theme.name}' theme to '{project.project_name}'.")
    db.session.commit()
    return redirect(url_for("visualizer.color_studio", project_id=project.id, theme_id=theme.id))


@visualizer_bp.route("/paint-calculator", methods=["GET", "POST"])
def paint_calculator():
    defaults = {
        "width_ft": 14.0,
        "height_ft": 10.0,
        "num_walls": 4,
        "num_doors": 1,
        "num_windows": 2,
        "num_coats": 2,
        "coverage_sqft_per_litre": 110.0,
        "door_area_each": 21.0,
        "window_area_each": 15.0,
    }
    result = None
    error = None

    if request.method == "POST":
        try:
            for key in defaults:
                raw = request.form.get(key)
                if raw is not None and raw != "":
                    defaults[key] = int(raw) if key in {"num_walls", "num_doors", "num_windows", "num_coats"} else float(raw)

            result = calculate_paint_quantity(**defaults)
            if current_user.is_authenticated:
                log_activity(
                    current_user.id,
                    "paint_estimated",
                    f"Calculated paint requirement: {result['required_litres']} L for {result['net_wall_area']} sq ft.",
                )
                db.session.commit()
        except (ValueError, TypeError) as exc:
            error = str(exc)
    else:
        result = calculate_paint_quantity(**defaults)

    return render_template(
        "studio/paint_calculator.html",
        inputs=defaults,
        result=result,
        error=error,
    )
