import base64
import io
import os
import tempfile
import pytest
from PIL import Image
from config import TestConfig
from app import create_app
from app.extensions import db
from app.models import DesignVersion, Favorite, PaintColor, Pattern, Project, RoomTheme, SavedDesign, User
from app.services.harmony_service import generate_harmonies
from app.services.paint_calculator import calculate_paint_quantity
from app.services.recommendation_service import get_smart_recommendations


def _make_png_bytes(width=120, height=90, color=(220, 215, 205)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_png_data_url(width=120, height=90, color=(155, 175, 145)) -> str:
    b64 = base64.b64encode(_make_png_bytes(width, height, color)).decode("ascii")
    return f"data:image/png;base64,{b64}"


@pytest.fixture
def app_ctx():
    tmp_dir = tempfile.TemporaryDirectory()

    class IsolatedTestConfig(TestConfig):
        INSTANCE_DIR = tmp_dir.name
        PRIVATE_UPLOAD_ROOT = os.path.join(tmp_dir.name, "private_uploads")
        ORIGINALS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "originals")
        MASKS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "masks")
        RENDERS_DIR = os.path.join(PRIVATE_UPLOAD_ROOT, "renders")
        PATTERNS_DIR = os.path.join(tmp_dir.name, "patterns")
        IMAGES_DIR = os.path.join(tmp_dir.name, "images")

    app = create_app(IsolatedTestConfig, generate_assets=False)
    yield app
    tmp_dir.cleanup()


@pytest.fixture
def client(app_ctx):
    return app_ctx.test_client()


def _register_and_login(client, email="user@example.com", password="Password123!", full_name="Test Designer"):
    return client.post(
        "/auth/register",
        data={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def test_seed_counts_and_public_pages(app_ctx, client):
    with app_ctx.app_context():
        assert PaintColor.query.count() >= 40
        assert Pattern.query.count() >= 10
        assert RoomTheme.query.count() >= 10
        admin = User.query.filter_by(role="admin").first()
        assert admin is not None

    for route in ["/", "/explore-colours", "/design-gallery", "/paint-calculator"]:
        res = client.get(route)
        assert res.status_code == 200


def test_auth_registration_login_logout_and_role_protection(app_ctx, client):
    res = _register_and_login(client, "alice@example.com")
    assert res.status_code == 200
    assert b"Welcome Back! Let's Make Your Space Beautiful." in res.data

    # Non-admin must get 403 on admin routes
    admin_res = client.get("/admin/")
    assert admin_res.status_code == 403

    # Logout and protected redirect check
    client.get("/auth/logout", follow_redirects=True)
    dash_res = client.get("/dashboard")
    assert dash_res.status_code == 302


def test_upload_validation_wall_selection_design_save_restore_and_isolation(app_ctx, client):
    _register_and_login(client, "owner@example.com")

    # Reject non-image spoofed upload
    bad_upload = client.post(
        "/projects/upload",
        data={
            "project_name": "Bad Upload",
            "room_type": "Living Room",
            "room_image": (io.BytesIO(b"not an image"), "fake.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_upload.status_code == 200
    assert b"corrupted or not a valid image" in bad_upload.data

    # Valid PNG upload
    good_upload = client.post(
        "/projects/upload",
        data={
            "project_name": "Sunlit Living Room",
            "room_type": "Living Room",
            "room_image": (io.BytesIO(_make_png_bytes()), "room.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert good_upload.status_code == 200
    assert b"Wall Selection Studio" in good_upload.data

    with app_ctx.app_context():
        proj = Project.query.filter_by(project_name="Sunlit Living Room").first()
        assert proj is not None
        proj_id = proj.id
        orig_path = os.path.join(app_ctx.config["ORIGINALS_DIR"], proj.original_image)
        assert os.path.isfile(orig_path)

    # Save wall selection mask & polygons
    sel_res = client.post(
        f"/visualizer/{proj_id}/save-selection",
        json={
            "selection": {
                "imageWidth": 120,
                "imageHeight": 90,
                "regions": [{"id": 1, "name": "Main Wall", "strokes": [], "polygons": [{"points": [{"x": 0, "y": 0}, {"x": 80, "y": 0}, {"x": 80, "y": 80}]}]}],
            },
            "mask_data_url": _make_png_data_url(),
        },
    )
    assert sel_res.status_code == 200
    assert sel_res.get_json()["ok"] is True

    # Save a painted design + version
    save_res = client.post(
        f"/visualizer/{proj_id}/save-design",
        json={
            "design_name": "Sage Calm Concept",
            "render_data_url": _make_png_data_url(),
            "color_settings": {"colorName": "Sage Green", "colorHex": "#9CAF88", "finish": "Matte"},
            "lighting_settings": {"lighting": "Natural Daylight"},
        },
    )
    assert save_res.status_code == 200
    save_json = save_res.get_json()
    assert save_json["ok"] is True
    version_id = save_json["version_id"]

    # Private media accessible to owner
    with app_ctx.app_context():
        proj = db.session.get(Project, proj_id)
        media_res = client.get(f"/projects/media/original/{proj_id}/{proj.original_image}")
        assert media_res.status_code == 200

    # Restore version
    restore_res = client.post(f"/projects/{proj_id}/restore/{version_id}", follow_redirects=True)
    assert restore_res.status_code == 200

    # Duplicate project
    dup_res = client.post(f"/projects/{proj_id}/duplicate", follow_redirects=True)
    assert dup_res.status_code == 200

    # Switch to a second user and verify strict 403 isolation
    client.get("/auth/logout")
    _register_and_login(client, "intruder@example.com")
    assert client.get(f"/visualizer/{proj_id}/color-studio").status_code == 403
    assert client.post(f"/projects/{proj_id}/delete").status_code == 403
    with app_ctx.app_context():
        proj = db.session.get(Project, proj_id)
        assert client.get(f"/projects/media/original/{proj_id}/{proj.original_image}").status_code == 403


def test_recommendations_harmony_favorites_and_calculator(app_ctx, client):
    with app_ctx.app_context():
        rec1 = get_smart_recommendations("Bedroom", "Minimalist", "Calm", "Neutral")
        names1 = [c["name"] for c in rec1["recommended_colors"]]
        assert names1 == ["Sage Green", "Warm Beige", "Ivory White"]

        rec2 = get_smart_recommendations("Living Room", "Luxury", "Elegant", "Dark")
        names2 = [c["name"] for c in rec2["recommended_colors"]]
        assert names2 == ["Charcoal Grey", "Champagne Beige", "Soft Gold"]

        rec3 = get_smart_recommendations("Kitchen", "Minimalist", "Fresh", "Light")
        names3 = [c["name"] for c in rec3["recommended_colors"]]
        assert names3 == ["Mint Green", "Cream White", "Light Grey"]

        harmony = generate_harmonies("#9CAF88")
        assert len(harmony["complementary"]) == 3
        assert len(harmony["analogous"]) == 3
        assert len(harmony["monochromatic"]) == 3
        assert len(harmony["triadic"]) == 3

    calc = calculate_paint_quantity(
        width_ft=12, height_ft=10, num_walls=4, num_doors=1, num_windows=2, num_coats=2, coverage_sqft_per_litre=100
    )
    # 12*10*4 = 480; - 21 - 30 = 429; *2 / 100 = 8.58 L
    assert calc["total_wall_area"] == 480.0
    assert calc["net_wall_area"] == 429.0
    assert calc["required_litres"] == 8.58

    # Favorites toggle API
    _register_and_login(client, "favuser@example.com")
    with app_ctx.app_context():
        color = PaintColor.query.first()
        color_id = color.id

    t1 = client.post("/api/favorites/toggle", json={"color_id": color_id})
    assert t1.status_code == 200 and t1.get_json()["favorited"] is True
    t2 = client.post("/api/favorites/toggle", json={"color_id": color_id})
    assert t2.status_code == 200 and t2.get_json()["favorited"] is False


def test_admin_crud_and_analytics(app_ctx, client):
    with app_ctx.app_context():
        admin_email = app_ctx.config["ADMIN_EMAIL"]
        admin_pw = app_ctx.config["ADMIN_PASSWORD"]

    login_res = client.post(
        "/auth/login",
        data={"email": admin_email, "password": admin_pw},
        follow_redirects=True,
    )
    assert login_res.status_code == 200

    assert client.get("/admin/").status_code == 200
    assert client.get("/admin/users").status_code == 200

    # Add a paint colour via Admin
    add_res = client.post(
        "/admin/colors",
        data={
            "action": "create",
            "name": "Nordic Mist Test",
            "hex_code": "#CAD5D8",
            "category": "Modern Greys",
            "finish": "Matte",
            "suggested_room": "Bedroom",
            "description": "Soft misty Scandinavian grey.",
        },
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    with app_ctx.app_context():
        assert PaintColor.query.filter_by(name="Nordic Mist Test").first() is not None

    # Upload a pattern via Admin
    pat_res = client.post(
        "/admin/patterns",
        data={
            "action": "create",
            "name": "Test Herringbone",
            "category": "Geometric",
            "scale": "1.0",
            "description": "Test pattern",
            "pattern_image": (io.BytesIO(_make_png_bytes(64, 64, (200, 190, 175))), "pat.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert pat_res.status_code == 200
    with app_ctx.app_context():
        assert Pattern.query.filter_by(name="Test Herringbone").first() is not None


def test_studio_subpages_profile_and_project_deletion_cleanup(app_ctx, client):
    _register_and_login(client, "studio@example.com")

    # Upload a room
    client.post(
        "/projects/upload",
        data={
            "project_name": "Delete Cleanup Room",
            "room_type": "Bedroom",
            "room_image": (io.BytesIO(_make_png_bytes()), "bedroom.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    with app_ctx.app_context():
        proj = Project.query.filter_by(project_name="Delete Cleanup Room").first()
        proj_id = proj.id
        orig_path = os.path.join(app_ctx.config["ORIGINALS_DIR"], proj.original_image)
        assert os.path.isfile(orig_path)

    for route in [
        f"/visualizer/{proj_id}/lighting",
        f"/visualizer/{proj_id}/wallpaper",
        f"/visualizer/{proj_id}/comparison",
        "/visualizer/recommendations",
        "/visualizer/themes",
        "/projects/",
        "/projects/history",
        "/favourites",
        "/profile",
    ]:
        assert client.get(route).status_code == 200

    # Delete project and confirm private file is removed
    del_res = client.post(f"/projects/{proj_id}/delete", follow_redirects=True)
    assert del_res.status_code == 200
    assert not os.path.isfile(orig_path)
    with app_ctx.app_context():
        assert db.session.get(Project, proj_id) is None

