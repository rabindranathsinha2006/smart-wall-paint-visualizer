# SMART WALL PAINT VISUALIZER

> **"Transform Your Walls. Visualize Your Imagination."**

A complete, production-structured Flask web application for virtual interior wall painting, interactive wall selection, smart colour matching, lighting & finish simulation, wallpaper texturing, before/after comparison, paint quantity estimation, and administrative analytics.

---

## Key Features

1. **Modern Luxury Landing Page & Public Gallery**
   - Interactive hero wall shade preview, 4-step workflow showcase, draggable before/after transformation slider, trending shades, curated room themes, demo testimonials, and FAQ accordion.
   - Public **Explore Colours** (`/explore-colours`) and **Design Gallery** (`/design-gallery`) browsers.
2. **Secure Authentication & Role-Based Access**
   - Registration, Login, Logout, Remember Me, Werkzeug password hashing, Flask-WTF CSRF protection, and strict `user` / `admin` access boundaries.
3. **User Dashboard & Project Management**
   - Statistics overview, recent projects, favourite colours & patterns, smart recommendations, design version history, activity log, rename, duplicate, download, and full deletion (including private media cleanup).
4. **Room Image Upload Studio (`/projects/upload`)**
   - Drag-and-drop JPG/JPEG/PNG upload with client & server validation, Pillow image verification, EXIF normalization, UUID filenames, private non-static file storage, and starter sample interior rooms.
5. **Interactive Wall Selection Studio (`/visualizer/<id>/wall-editor`)**
   - HTML5 Canvas editor with **Brush**, **Polygon**, **Eraser**, **Undo/Redo**, **Clear**, **Zoom In/Out**, **Reset**, and **Multi-Region Wall Support** (paint multiple walls in distinct colours).
   - Preserves original photographs untouched; stores wall geometry JSON + anti-aliased PNG masks separately.
6. **Smart Colour Studio (`/visualizer/<id>/color-studio`)**
   - 45+ seeded paint colours across 10 categories with luminance-preserving Canvas compositing (retaining wall shadows, ambient occlusion, and plaster texture).
   - Live Opacity, Brightness, Intensity sliders, **Matte / Satin / Glossy** finish simulator, and **4 Lighting Conditions**.
7. **Smart Colour Recommendation Engine (`/visualizer/recommendations`)**
   - Rule-based recommendation logic factoring Room Type, Style, Mood, and Tonal Preference with one-click application to projects.
8. **Colour Harmony Engine**
   - Real-time HSL/RGB colour theory calculation for Complementary, Analogous, Monochromatic, and Triadic palettes.
9. **Room Theme Library (`/visualizer/themes`)**
   - 10 curated interior design themes with coordinated palettes and one-click project application.
10. **Wallpaper & Texture Studio (`/visualizer/<id>/wallpaper`)**
    - 12 seamless tileable wallpaper textures (Floral, Geometric, Abstract, Brick, Marble, Wood, Concrete, Minimalist, Nature, Luxury Patterns) with scale, opacity, and rotation controls.
11. **Lighting Simulation Studio (`/visualizer/<id>/lighting`)**
    - Side-by-side visual approximation grid for Natural Daylight, Warm Evening Light, Cool White Light, and Soft Ambient Light.
12. **Before-and-After Comparison Studio (`/visualizer/<id>/comparison`)**
    - Draggable split slider, side-by-side view, live two-colour variation comparison, and full-resolution PNG Canvas export.
13. **Paint Quantity Estimator (`/paint-calculator`)**
    - Calculates total wall area, door/window deductions, net paintable area, and estimated litres required with coverage disclaimer.
14. **Admin Dashboard (`/admin/`)**
    - Real SQLite-backed Chart.js analytics (registrations, project trends, popular colours, room types, patterns), Paint Colour CRUD, Pattern upload/CRUD, and User activation/deactivation.

---

## Project Architecture

```text
WALL PAINT VISUALIZER/
├── app/
│   ├── __init__.py                  # Application factory, blueprints, error handlers, seeding
│   ├── extensions.py                # SQLAlchemy, LoginManager, CSRFProtect
│   ├── models.py                    # ORM models (User, Project, PaintColor, Pattern, RoomTheme, SavedDesign, Favorite, DesignVersion, UserActivity)
│   ├── seed.py                      # Idempotent seeding (45 colours, 12 patterns, 10 themes, admin bootstrap)
│   ├── auth/                        # Authentication forms & routes
│   ├── main/                        # Landing page, explore colours, gallery, dashboard, favourites, profile
│   ├── projects/                    # Upload studio, sample rooms, private media server, project CRUD & history
│   ├── visualizer/                  # Wall editor, colour studio, lighting, wallpaper, comparison, recommendations, themes, calculator
│   ├── admin/                       # Admin analytics & management routes
│   ├── services/                    # image_service, recommendation_service, harmony_service, paint_calculator
│   ├── utils/                       # decorators, asset_generator (seamless textures & sample rooms)
│   ├── templates/                   # Jinja2 templates
│   └── static/                      # CSS, JS Canvas engines, generated patterns & showcase images
├── instance/                        # SQLite DB & private_uploads/ (originals, masks, renders)
├── tests/test_app.py                # Automated pytest suite
├── config.py                        # App configuration
├── run.py                           # Application entry point
├── requirements.txt
└── .env.example
```

---

## Installation & Setup (Windows / VS Code / PowerShell)

1. **Navigate to the project directory**:
   ```powershell
   cd "c:\Users\rabin\OneDrive\Documents\WALL PAINT VISUALIZER"
   ```

2. **Install Python dependencies**:
   ```powershell
   python -m pip install -r requirements.txt
   ```
   *(If using the `.venv` virtual environment on Windows PowerShell where script activation is restricted, invoke `.\.venv\Scripts\python.exe` directly.)*

3. **Configure environment variables**:
   Copy `.env.example` to `.env` and update `SECRET_KEY` and admin credentials as needed:
   ```powershell
   Copy-Item .env.example .env
   ```

4. **Run the application**:
   ```powershell
   python run.py
   ```
   On first startup, the app automatically:
   - Creates the SQLite database in `instance/smart_wall_visualizer.db`
   - Generates 12 seamless tileable wallpaper PNGs in `app/static/patterns/` and curated room visuals in `app/static/images/`
   - Seeds 45 paint colours, 12 patterns, 10 room themes, and the default administrator account from `.env` (`ADMIN_EMAIL` / `ADMIN_PASSWORD`).

5. **Open in Browser**:
   Visit `http://127.0.0.1:5000`

---

## Default Admin Setup

Configured via `.env` (defaults in `config.py` / `.env.example`):
- **Email**: `admin@smartwallvisualizer.com`
- **Password**: `Admin@Visual2026!`

Change `ADMIN_PASSWORD` and `SECRET_KEY` in `.env` before deploying.

---

## Image-Processing Pipeline

1. **Secure Upload**: Images are verified via Pillow (`Image.verify()`), EXIF-transposed, stripped of EXIF metadata, capped at 1920px max dimension, saved with UUID filenames in `instance/private_uploads/originals/`, and served only to authenticated owners/admins via `/projects/media/...`.
2. **Manual Wall Masking**: `wall_editor.js` tracks multi-region brush strokes, eraser strokes, and closed polygons in exact natural image coordinates, generating an anti-aliased RGBA mask PNG (`instance/private_uploads/masks/`) where the Red channel encodes region IDs and Alpha encodes coverage.
3. **Luminance-Preserving Painting (`paint_engine.js`)**:
   - Reads pixel RGB via `getImageData()`.
   - Computes relative wall luminance normalized against the average luminance of masked wall pixels so shadows, corners, and plaster texture remain intact.
   - Applies paint finish specular highlights (`Matte`, `Satin`, `Glossy`), lighting temperature multipliers, and rotated/scaled repeatable wallpaper patterns.
   - Exports full-resolution PNGs directly from Canvas via `toBlob()` / `toDataURL()`.

---

## Running Tests

```powershell
python -m pytest -v
```

---

## Production Deployment Notes

- Set `FLASK_ENV=production` and a strong random `SECRET_KEY` in `.env`.
- Serve behind a WSGI server such as Waitress on Windows (`pip install waitress` -> `waitress-serve --host=0.0.0.0 --port=5000 run:app`) or Gunicorn behind Nginx on Linux.
- Back up `instance/smart_wall_visualizer.db` and `instance/private_uploads/` regularly.
