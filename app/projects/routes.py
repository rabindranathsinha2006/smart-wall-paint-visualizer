import os
import shutil
import uuid
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required
from app.extensions import db
from app.models import DesignVersion, Project, SavedDesign, log_activity
from app.services.image_service import (
    copy_sample_room_to_private,
    safe_delete_private_file,
    validate_and_save_upload,
)

projects_bp = Blueprint("projects", __name__, url_prefix="/projects")

ROOM_TYPES = ["Living Room", "Bedroom", "Kitchen", "Bathroom", "Dining Room"]


def _get_owned_project(project_id: int) -> Project:
    project = db.session.get(Project, project_id)
    if not project:
        abort(404)
    if project.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return project


@projects_bp.route("/")
@login_required
def list_projects():
    projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return render_template("dashboard/projects.html", projects=projects, room_types=ROOM_TYPES)


@projects_bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip() or "My Room Visualization"
        room_type = request.form.get("room_type", "Living Room")
        if room_type not in ROOM_TYPES:
            room_type = "Living Room"

        file_storage = request.files.get("room_image")
        try:
            filename, width, height = validate_and_save_upload(file_storage)
        except ValueError as err:
            flash(str(err), "danger")
            return render_template(
                "studio/upload.html",
                room_types=ROOM_TYPES,
                max_upload_mb=current_app.config["MAX_UPLOAD_MB"],
            )

        project = Project(
            user_id=current_user.id,
            project_name=project_name[:160],
            original_image=filename,
            room_type=room_type,
        )
        project.set_wall_selection({"regions": [], "imageWidth": width, "imageHeight": height})
        db.session.add(project)
        db.session.flush()
        log_activity(current_user.id, "project_created", f"Uploaded room photo for '{project.project_name}'.")
        db.session.commit()

        flash("Room photograph uploaded securely. Now mark the walls you want to paint.", "success")
        return redirect(url_for("visualizer.wall_editor", project_id=project.id))

    return render_template(
        "studio/upload.html",
        room_types=ROOM_TYPES,
        max_upload_mb=current_app.config["MAX_UPLOAD_MB"],
    )


@projects_bp.route("/use-sample", methods=["POST"])
@login_required
def use_sample():
    sample_map = {
        "sample_living.png": ("Modern Living Room Sample", "Living Room"),
        "sample_bedroom.png": ("Minimalist Bedroom Sample", "Bedroom"),
        "sample_dining.png": ("Contemporary Dining Sample", "Dining Room"),
    }
    sample_file = request.form.get("sample_file", "sample_living.png")
    if sample_file not in sample_map:
        sample_file = "sample_living.png"

    default_name, room_type = sample_map[sample_file]
    try:
        filename, width, height = copy_sample_room_to_private(sample_file)
    except ValueError as err:
        flash(str(err), "danger")
        return redirect(url_for("projects.upload"))

    project = Project(
        user_id=current_user.id,
        project_name=default_name,
        original_image=filename,
        room_type=room_type,
    )
    project.set_wall_selection({"regions": [], "imageWidth": width, "imageHeight": height})
    db.session.add(project)
    db.session.flush()
    log_activity(current_user.id, "sample_started", f"Started visualization from sample '{default_name}'.")
    db.session.commit()

    flash("Sample room loaded. Select wall areas to begin visualizing colours.", "success")
    return redirect(url_for("visualizer.wall_editor", project_id=project.id))


@projects_bp.route("/media/<kind>/<int:project_id>/<path:filename>")
@login_required
def serve_private_media(kind: str, project_id: int, filename: str):
    """Serve private room images, masks, and renders strictly to project owner or admin."""
    project = _get_owned_project(project_id)
    safe_name = os.path.basename(filename)

    dir_map = {
        "original": current_app.config["ORIGINALS_DIR"],
        "mask": current_app.config["MASKS_DIR"],
        "render": current_app.config["RENDERS_DIR"],
    }
    target_dir = dir_map.get(kind)
    if not target_dir:
        abort(404)

    # Verify filename belongs to this project or one of its versions/designs
    allowed_names = {project.original_image, project.mask_image, project.final_image}
    allowed_names.update(v.image_filename for v in project.versions.all())
    allowed_names.update(d.preview_image for d in project.saved_designs.all())

    if safe_name not in allowed_names:
        abort(403)

    file_path = os.path.join(target_dir, safe_name)
    if not os.path.isfile(file_path):
        abort(404)

    return send_from_directory(target_dir, safe_name)


@projects_bp.route("/history")
@login_required
def history():
    projects = (
        Project.query.filter_by(user_id=current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    saved_designs = (
        SavedDesign.query.filter_by(user_id=current_user.id)
        .order_by(SavedDesign.created_at.desc())
        .all()
    )
    versions = (
        DesignVersion.query.join(Project, DesignVersion.project_id == Project.id)
        .filter(Project.user_id == current_user.id)
        .order_by(DesignVersion.created_at.desc())
        .all()
    )
    return render_template(
        "dashboard/history.html",
        projects=projects,
        saved_designs=saved_designs,
        versions=versions,
    )


@projects_bp.route("/<int:project_id>/rename", methods=["POST"])
@login_required
def rename_project(project_id: int):
    project = _get_owned_project(project_id)
    new_name = request.form.get("project_name", "").strip()
    if len(new_name) < 2:
        flash("Project name must be at least 2 characters.", "danger")
    else:
        old_name = project.project_name
        project.project_name = new_name[:160]
        log_activity(current_user.id, "project_renamed", f"Renamed '{old_name}' to '{project.project_name}'.")
        db.session.commit()
        flash("Project renamed successfully.", "success")
    return redirect(url_for("projects.list_projects"))


@projects_bp.route("/<int:project_id>/duplicate", methods=["POST"])
@login_required
def duplicate_project(project_id: int):
    project = _get_owned_project(project_id)
    ext = project.original_image.rsplit(".", 1)[-1]
    new_orig = f"room_{uuid.uuid4().hex}.{ext}"
    src_orig = os.path.join(current_app.config["ORIGINALS_DIR"], os.path.basename(project.original_image))
    dst_orig = os.path.join(current_app.config["ORIGINALS_DIR"], new_orig)
    if os.path.isfile(src_orig):
        shutil.copy2(src_orig, dst_orig)

    new_mask = None
    if project.mask_image:
        src_mask = os.path.join(current_app.config["MASKS_DIR"], os.path.basename(project.mask_image))
        if os.path.isfile(src_mask):
            new_mask = f"mask_{uuid.uuid4().hex}.png"
            shutil.copy2(src_mask, os.path.join(current_app.config["MASKS_DIR"], new_mask))

    new_final = None
    if project.final_image:
        src_final = os.path.join(current_app.config["RENDERS_DIR"], os.path.basename(project.final_image))
        if os.path.isfile(src_final):
            new_final = f"render_{uuid.uuid4().hex}.png"
            shutil.copy2(src_final, os.path.join(current_app.config["RENDERS_DIR"], new_final))

    clone = Project(
        user_id=current_user.id,
        project_name=f"{project.project_name} (Copy)"[:160],
        original_image=new_orig,
        final_image=new_final,
        mask_image=new_mask,
        room_type=project.room_type,
        wall_selection_json=project.wall_selection_json,
        active_color_name=project.active_color_name,
        active_color_hex=project.active_color_hex,
    )
    db.session.add(clone)
    db.session.flush()
    log_activity(current_user.id, "project_duplicated", f"Duplicated project '{project.project_name}'.")
    db.session.commit()
    flash("Project duplicated! You can now test a new colour variation.", "success")
    return redirect(url_for("visualizer.color_studio", project_id=clone.id))


@projects_bp.route("/<int:project_id>/restore/<int:version_id>", methods=["POST"])
@login_required
def restore_version(project_id: int, version_id: int):
    project = _get_owned_project(project_id)
    version = db.session.get(DesignVersion, version_id)
    if not version or version.project_id != project.id:
        abort(404)

    settings = version.get_settings()
    project.final_image = version.image_filename
    if settings.get("active_color_name"):
        project.active_color_name = settings.get("active_color_name")
    if settings.get("active_color_hex"):
        project.active_color_hex = settings.get("active_color_hex")
    if settings.get("wall_selection"):
        project.set_wall_selection(settings["wall_selection"])

    log_activity(
        current_user.id,
        "version_restored",
        f"Restored version '{version.version_name}' on '{project.project_name}'.",
    )
    db.session.commit()
    flash(f"Restored version '{version.version_name}'.", "success")
    return redirect(url_for("visualizer.color_studio", project_id=project.id, restored_version=version.id))


@projects_bp.route("/<int:project_id>/download")
@login_required
def download_project(project_id: int):
    project = _get_owned_project(project_id)
    if project.final_image:
        target_dir = current_app.config["RENDERS_DIR"]
        filename = os.path.basename(project.final_image)
    else:
        target_dir = current_app.config["ORIGINALS_DIR"]
        filename = os.path.basename(project.original_image)

    if not os.path.isfile(os.path.join(target_dir, filename)):
        abort(404)

    return send_from_directory(
        target_dir,
        filename,
        as_attachment=True,
        download_name=f"{project.project_name.replace(' ', '_')}.png",
    )


@projects_bp.route("/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id: int):
    project = _get_owned_project(project_id)
    proj_name = project.project_name

    # Delete all private files owned by this project
    safe_delete_private_file(current_app.config["ORIGINALS_DIR"], project.original_image)
    safe_delete_private_file(current_app.config["MASKS_DIR"], project.mask_image)
    safe_delete_private_file(current_app.config["RENDERS_DIR"], project.final_image)
    for v in project.versions.all():
        safe_delete_private_file(current_app.config["RENDERS_DIR"], v.image_filename)
    for d in project.saved_designs.all():
        safe_delete_private_file(current_app.config["RENDERS_DIR"], d.preview_image)

    db.session.delete(project)
    log_activity(current_user.id, "project_deleted", f"Deleted project '{proj_name}' and its private photos.")
    db.session.commit()
    flash(f"Deleted '{proj_name}' and removed its room photographs.", "info")
    return redirect(url_for("projects.list_projects"))
