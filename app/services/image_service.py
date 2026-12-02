import base64
import io
import os
import uuid
from typing import Optional
from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_PIL_FORMATS = {"JPEG", "PNG"}


def allowed_extension(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def validate_and_save_upload(file_storage) -> tuple[str, int, int]:
    """
    Validate actual image content using Pillow, strip EXIF/fix orientation,
    save under a UUID filename in private originals storage, and return
    (filename, width, height).
    """
    if not file_storage or not file_storage.filename:
        raise ValueError("Please select an image file to upload.")

    if not allowed_extension(file_storage.filename):
        raise ValueError("Unsupported file extension. Please upload a JPG, JPEG, or PNG image.")

    raw_bytes = file_storage.read()
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")

    max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
    if len(raw_bytes) > max_bytes:
        raise ValueError(f"File exceeds the maximum limit of {current_app.config['MAX_UPLOAD_MB']} MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.format not in ALLOWED_PIL_FORMATS:
                raise ValueError("Invalid image format. Only valid JPEG and PNG images are permitted.")
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")
            elif img.mode == "RGBA":
                # Composite transparency cleanly onto neutral white for room photos
                bg = Image.new("RGB", img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[3])
                img = bg

            # Cap overly huge camera photos gently while preserving aspect ratio for crisp Canvas editing
            max_dim = 1920
            if max(img.size) > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

            width, height = img.size
            os.makedirs(current_app.config["ORIGINALS_DIR"], exist_ok=True)
            ext = "png" if file_storage.filename.lower().endswith(".png") else "jpg"
            unique_name = f"room_{uuid.uuid4().hex}.{ext}"
            dest_path = os.path.join(current_app.config["ORIGINALS_DIR"], unique_name)

            if ext == "png":
                img.save(dest_path, format="PNG", optimize=True)
            else:
                img.save(dest_path, format="JPEG", quality=92, optimize=True)

            return unique_name, width, height
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("The uploaded file is corrupted or not a valid image.") from exc


def copy_sample_room_to_private(sample_filename: str) -> tuple[str, int, int]:
    """Copy a curated sample room image into private originals storage with a new UUID."""
    safe_name = os.path.basename(sample_filename)
    src_path = os.path.join(current_app.config["IMAGES_DIR"], safe_name)
    if not os.path.exists(src_path):
        raise ValueError("Selected sample room was not found.")

    os.makedirs(current_app.config["ORIGINALS_DIR"], exist_ok=True)
    unique_name = f"room_{uuid.uuid4().hex}.png"
    dest_path = os.path.join(current_app.config["ORIGINALS_DIR"], unique_name)

    with Image.open(src_path) as img:
        img = img.convert("RGB")
        width, height = img.size
        img.save(dest_path, format="PNG")
    return unique_name, width, height


def save_data_url_png(data_url: str, target_dir: str, prefix: str = "img") -> str:
    """Decode a base64 PNG data URL from HTML5 Canvas and store it securely."""
    if not data_url or "," not in data_url:
        raise ValueError("Invalid canvas image payload.")

    header, b64_data = data_url.split(",", 1)
    if "image/png" not in header and "image/jpeg" not in header:
        raise ValueError("Canvas export must be PNG or JPEG.")

    try:
        binary = base64.b64decode(b64_data)
        with Image.open(io.BytesIO(binary)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(binary)) as img:
            os.makedirs(target_dir, exist_ok=True)
            unique_name = f"{prefix}_{uuid.uuid4().hex}.png"
            dest_path = os.path.join(target_dir, unique_name)
            img.save(dest_path, format="PNG")
            return unique_name
    except Exception as exc:
        raise ValueError("Failed to decode canvas image data.") from exc


def validate_and_save_pattern_upload(file_storage) -> str:
    """Validate and save an uploaded seamless pattern image into static/patterns/."""
    if not file_storage or not file_storage.filename:
        raise ValueError("Pattern image file is required.")
    if not allowed_extension(file_storage.filename):
        raise ValueError("Pattern image must be JPG, JPEG, or PNG.")

    raw_bytes = file_storage.read()
    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((512, 512), Image.Resampling.LANCZOS)
            os.makedirs(current_app.config["PATTERNS_DIR"], exist_ok=True)
            unique_name = f"pat_{uuid.uuid4().hex}.png"
            img.save(os.path.join(current_app.config["PATTERNS_DIR"], unique_name), format="PNG")
            return unique_name
    except Exception as exc:
        raise ValueError("Invalid pattern image file.") from exc


def safe_delete_private_file(directory: str, filename: Optional[str]) -> None:
    """Delete a file from a private directory safely without traversing paths."""
    if not filename:
        return
    safe_name = os.path.basename(filename)
    path = os.path.join(directory, safe_name)
    if os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass
