import json
from flask import current_app
from app.extensions import db
from app.models import PaintColor, Pattern, RoomTheme, User


def _hex_to_rgb_str(hex_code: str) -> str:
    h = hex_code.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgb({r}, {g}, {b})"


PAINT_COLORS_DATA = [
    # 1. Elegant Whites (5)
    ("Ivory White", "#FFFFF0", "Elegant Whites", "Luminous warm white with subtle cream undertones for airy luxury spaces.", "Living Room", "Matte"),
    ("Cream White", "#FFFDD0", "Elegant Whites", "Soft butter-cream white that warms north-facing rooms effortlessly.", "Kitchen", "Satin"),
    ("Alabaster Silk", "#F6F3EC", "Elegant Whites", "Timeless gallery white designed to showcase natural sunlight and artwork.", "Living Room", "Matte"),
    ("Chalk Linen", "#EFECE6", "Elegant Whites", "Crisp mineral white with a velvety architectural plaster finish.", "Bedroom", "Matte"),
    ("Porcelain Mist", "#F4F6F7", "Elegant Whites", "Clean contemporary white with the faintest cool morning tint.", "Bathroom", "Satin"),

    # 2. Warm Neutrals (5)
    ("Warm Beige", "#D8C3A5", "Warm Neutrals", "Sun-washed cashmere beige that brings effortless calm to living spaces.", "Living Room", "Matte"),
    ("Sandstone", "#C2B280", "Warm Neutrals", "Organic desert stone neutral with rich golden-taupe warmth.", "Dining Room", "Matte"),
    ("Champagne Beige", "#E8DDCC", "Warm Neutrals", "Refined celebratory neutral pairing seamlessly with brass and oak.", "Living Room", "Satin"),
    ("Oatmeal Cashmere", "#DDD2C2", "Warm Neutrals", "Cozy organic neutral ideal for serene bedrooms and reading corners.", "Bedroom", "Matte"),
    ("Almond Latte", "#C9B39B", "Warm Neutrals", "Grounded café-au-lait shade that anchors open-plan interiors.", "Dining Room", "Satin"),

    # 3. Earthy Colours (5)
    ("Terracotta", "#C76B4A", "Earthy Colours", "Sun-baked Mediterranean clay hue full of artisanal warmth and depth.", "Living Room", "Matte"),
    ("Sienna Clay", "#C77B5A", "Earthy Colours", "Muted desert terracotta engineered for modern statement walls.", "Dining Room", "Matte"),
    ("Raw Umber", "#8B6F56", "Earthy Colours", "Rich organic earth tone bringing grounded intimacy to dining areas.", "Dining Room", "Matte"),
    ("Warm Ochre", "#CC9952", "Earthy Colours", "Golden mineral ochre that glows richly under warm evening lighting.", "Living Room", "Satin"),
    ("Canyon Rust", "#A5523B", "Earthy Colours", "Deep artisanal rust shade suited for expressive accent walls.", "Living Room", "Matte"),

    # 4. Ocean Blues (4)
    ("Ocean Breeze", "#87CEEB", "Ocean Blues", "Refreshing coastal sky-blue that opens up compact rooms visually.", "Bedroom", "Satin"),
    ("Powder Blue", "#B0E0E6", "Ocean Blues", "Airy sea-glass blue ideal for spa-like bathrooms and tranquil bedrooms.", "Bathroom", "Satin"),
    ("Aegean Teal", "#4E808D", "Ocean Blues", "Sophisticated mid-tone coastal teal with calming depth.", "Bathroom", "Satin"),
    ("Nordic Slate Blue", "#6C8396", "Ocean Blues", "Muted Scandinavian fjord blue with understated elegance.", "Bedroom", "Matte"),

    # 5. Nature Greens (5)
    ("Sage Green", "#9CAF88", "Nature Greens", "Restorative botanical sage inspired by sun-dappled eucalyptus leaves.", "Bedroom", "Matte"),
    ("Forest Green", "#228B22", "Nature Greens", "Lush woodland evergreen that transforms studies and dining rooms.", "Dining Room", "Satin"),
    ("Olive Grove", "#7F8F6B", "Nature Greens", "Mediterranean olive leaf green balancing earthy warmth and freshness.", "Kitchen", "Matte"),
    ("Mint Green", "#BFE3CC", "Nature Greens", "Crisp herbaceous mint delivering an uplifting fresh kitchen aesthetic.", "Kitchen", "Satin"),
    ("Moss Canopy", "#5B6F52", "Nature Greens", "Deep organic moss tone perfect for cozy, nature-inspired sanctuaries.", "Living Room", "Matte"),

    # 6. Soft Pastels (4)
    ("Soft Lavender", "#C8A2C8", "Soft Pastels", "Dreamy twilight lilac bringing gentle serenity to bedrooms.", "Bedroom", "Matte"),
    ("Peach Whisper", "#F3D3BD", "Soft Pastels", "Delicate sunlit apricot pastel that flatters natural skin tones.", "Bedroom", "Matte"),
    ("Buttercream Mist", "#F5E9C9", "Soft Pastels", "Soft pastel sunlight hue brightening kitchens and breakfast nooks.", "Kitchen", "Satin"),
    ("Seafoam Whisper", "#CFE3DC", "Soft Pastels", "Tranquil spa pastel blending soft green and coastal mist.", "Bathroom", "Satin"),

    # 7. Luxury Dark Shades (5)
    ("Charcoal Grey", "#36454F", "Luxury Dark Shades", "Architectural blue-charcoal delivering dramatic gallery sophistication.", "Living Room", "Matte"),
    ("Obsidian Velvet", "#252525", "Luxury Dark Shades", "Deep tailored charcoal-black crafted for high-contrast luxury rooms.", "Living Room", "Matte"),
    ("Midnight Indigo", "#233044", "Luxury Dark Shades", "Tailored navy-indigo creating cocooning warmth for evening retreats.", "Bedroom", "Satin"),
    ("Espresso Noir", "#3D2E28", "Luxury Dark Shades", "Sumptuous roasted-espresso brown ideal for moody dining spaces.", "Dining Room", "Satin"),
    ("Emerald Velvet", "#1F4B3E", "Luxury Dark Shades", "Opulent jewel-toned emerald designed to pair with muted gold accents.", "Dining Room", "Glossy"),

    # 8. Modern Greys (4)
    ("Light Grey", "#D6D8DA", "Modern Greys", "Balanced architectural silver-grey for bright, minimalist interiors.", "Kitchen", "Satin"),
    ("Pebble Ash", "#B5B2AA", "Modern Greys", "Warm greige bridging contemporary minimalism and natural stone.", "Living Room", "Matte"),
    ("Concrete Loft", "#8E9296", "Modern Greys", "Urban neutral grey inspired by smooth poured architectural concrete.", "Living Room", "Matte"),
    ("Graphite Mist", "#5B6166", "Modern Greys", "Refined mid-dark slate grey with crisp modern definition.", "Dining Room", "Satin"),

    # 9. Romantic Pinks (4)
    ("Dusty Rose", "#DCAE96", "Romantic Pinks", "Velvety plaster rose combining vintage romance and modern warmth.", "Bedroom", "Matte"),
    ("Blush Clay", "#E6C7BE", "Romantic Pinks", "Subtle architectural blush pink that acts like a warm neutral.", "Living Room", "Matte"),
    ("Mauve Silk", "#B88C94", "Romantic Pinks", "Sophisticated muted plum-rose tailored for intimate dressing spaces.", "Bedroom", "Satin"),
    ("Coral Blossom", "#E29587", "Romantic Pinks", "Warm sunlit coral-pink adding cheerful character to creative rooms.", "Dining Room", "Satin"),

    # 10. Bold Accent Colours (4)
    ("Royal Cobalt", "#2B4C8C", "Bold Accent Colours", "Confident architectural cobalt blue built for striking feature walls.", "Living Room", "Glossy"),
    ("Soft Gold", "#C3A66B", "Bold Accent Colours", "Burnished champagne gold accent tone radiating understated luxury.", "Dining Room", "Satin"),
    ("Burnt Saffron", "#D9822B", "Bold Accent Colours", "Vibrant spiced amber bringing bold energy to social spaces.", "Dining Room", "Glossy"),
    ("Deep Plum", "#5D3754", "Bold Accent Colours", "Regal aubergine accent shade with rich evening depth.", "Bedroom", "Satin"),
]


PATTERNS_DATA = [
    ("Botanical Meadow", "Hand-illustrated soft floral blossoms and sage stems on warm ivory.", "Floral", "pattern_floral.png", 1.0),
    ("Gilded Diamond Lattice", "Refined geometric diamond linework in warm champagne gold.", "Geometric", "pattern_geometric.png", 1.0),
    ("Sienna Brushstrokes", "Organic layered abstract shapes in terracotta, sage, and gold.", "Abstract", "pattern_abstract.png", 1.1),
    ("Heritage Clay Brick", "Textured artisanal terracotta brickwork with soft lime mortar.", "Brick", "pattern_brick.png", 1.0),
    ("Carrara Gold Vein", "Polished Italian marble texture kissed with delicate gold veining.", "Marble", "pattern_marble.png", 1.2),
    ("Nordic Oak Planks", "Warm vertical natural oak wood slats with subtle grain variation.", "Wood", "pattern_wood.png", 1.0),
    ("Architectural Plaster Concrete", "Smooth contemporary micro-cement texture with tonal clouds.", "Concrete", "pattern_concrete.png", 1.1),
    ("Raw Belgian Linen", "Subtle woven minimalist textile finish in warm sand.", "Minimalist", "pattern_minimalist.png", 0.9),
    ("Eucalyptus Canopy", "Serene repeating botanical leaves on soft sage-tinted plaster.", "Nature", "pattern_nature.png", 1.0),
    ("Art Deco Fan Noir", "Charcoal luxury fan motif accented with brushed metallic gold arcs.", "Luxury Patterns", "pattern_luxury.png", 1.0),
    ("Venetian Terrazzo", "Speckled mineral stone aggregate in warm terracotta and sage.", "Abstract", "pattern_terrazzo.png", 0.95),
    ("Fluted Acoustic Panel", "Contemporary architectural fluted vertical relief wall texture.", "Minimalist", "pattern_fluted.png", 1.0),
]


ROOM_THEMES_DATA = [
    (
        "Scandinavian Minimalist",
        "Airy pale neutrals paired with soft botanical greens and raw oak textures for calm daily living.",
        "theme_scandinavian.png",
        [{"name": "Chalk Linen", "hex": "#EFECE6"}, {"name": "Sage Green", "hex": "#9CAF88"}, {"name": "Pebble Ash", "hex": "#B5B2AA"}],
        "Living Room",
        "Minimalist",
    ),
    (
        "Modern Luxury",
        "Dramatic charcoal depth balanced with warm champagne beige and burnished gold accents.",
        "theme_luxury.png",
        [{"name": "Charcoal Grey", "hex": "#36454F"}, {"name": "Champagne Beige", "hex": "#E8DDCC"}, {"name": "Soft Gold", "hex": "#C3A66B"}],
        "Living Room",
        "Luxury",
    ),
    (
        "Earthy Natural",
        "Sun-baked terracotta clay and sandstone neutrals rooted in organic Mediterranean craft.",
        "theme_earthy.png",
        [{"name": "Sienna Clay", "hex": "#C77B5A"}, {"name": "Warm Beige", "hex": "#D8C3A5"}, {"name": "Olive Grove", "hex": "#7F8F6B"}],
        "Living Room",
        "Nature-Inspired",
    ),
    (
        "Coastal Blue",
        "Breezy ocean blues and crisp ivory whites evoking sunlit seaside retreats.",
        "theme_coastal.png",
        [{"name": "Ocean Breeze", "hex": "#87CEEB"}, {"name": "Ivory White", "hex": "#FFFFF0"}, {"name": "Powder Blue", "hex": "#B0E0E6"}],
        "Bedroom",
        "Calm",
    ),
    (
        "Warm Contemporary",
        "Inviting cashmere neutrals layered with muted sage for effortless modern entertaining.",
        "theme_contemporary.png",
        [{"name": "Warm Beige", "hex": "#D8C3A5"}, {"name": "Sage Green", "hex": "#9CAF88"}, {"name": "Alabaster Silk", "hex": "#F6F3EC"}],
        "Dining Room",
        "Modern",
    ),
    (
        "Classic Elegance",
        "Timeless gallery whites paired with sandstone taupe for tailored architectural mouldings.",
        "theme_classic.png",
        [{"name": "Ivory White", "hex": "#FFFFF0"}, {"name": "Sandstone", "hex": "#C2B280"}, {"name": "Soft Gold", "hex": "#C3A66B"}],
        "Living Room",
        "Classic",
    ),
    (
        "Bohemian Style",
        "Expressive terracotta, dusty rose, and warm ochre layered for warm creative sanctuaries.",
        "theme_bohemian.png",
        [{"name": "Terracotta", "hex": "#C76B4A"}, {"name": "Dusty Rose", "hex": "#DCAE96"}, {"name": "Warm Ochre", "hex": "#CC9952"}],
        "Bedroom",
        "Warm",
    ),
    (
        "Minimal White",
        "Pure monochrome whites and whisper-soft linen tones maximizing daylight reflection.",
        "theme_minimal_white.png",
        [{"name": "Alabaster Silk", "hex": "#F6F3EC"}, {"name": "Chalk Linen", "hex": "#EFECE6"}, {"name": "Cream White", "hex": "#FFFDD0"}],
        "Living Room",
        "Minimalist",
    ),
    (
        "Modern Industrial",
        "Architectural concrete greys and raw umber tones crafted for loft-inspired dining spaces.",
        "theme_industrial.png",
        [{"name": "Graphite Mist", "hex": "#5B6166"}, {"name": "Raw Umber", "hex": "#8B6F56"}, {"name": "Concrete Loft", "hex": "#8E9296"}],
        "Dining Room",
        "Modern",
    ),
    (
        "Pastel Dream",
        "Gentle dusty rose, soft lavender, and creamy white creating restful poetic bedrooms.",
        "theme_pastel.png",
        [{"name": "Dusty Rose", "hex": "#DCAE96"}, {"name": "Soft Lavender", "hex": "#C8A2C8"}, {"name": "Cream White", "hex": "#FFFDD0"}],
        "Bedroom",
        "Soft",
    ),
]


def seed_database() -> None:
    """Populate default paint colours, patterns, room themes, and admin account idempotently."""
    # Seed Paint Colors
    existing_colors = {c.name for c in PaintColor.query.with_entities(PaintColor.name).all()}
    for name, hex_code, category, desc, room, finish in PAINT_COLORS_DATA:
        if name not in existing_colors:
            db.session.add(
                PaintColor(
                    name=name,
                    hex_code=hex_code,
                    rgb_value=_hex_to_rgb_str(hex_code),
                    category=category,
                    description=desc,
                    suggested_room=room,
                    finish=finish,
                )
            )

    # Seed Patterns
    existing_patterns = {p.name for p in Pattern.query.with_entities(Pattern.name).all()}
    for name, desc, category, filename, scale in PATTERNS_DATA:
        if name not in existing_patterns:
            db.session.add(
                Pattern(
                    name=name,
                    description=desc,
                    category=category,
                    image_filename=filename,
                    scale=scale,
                )
            )

    # Seed Room Themes
    existing_themes = {t.name for t in RoomTheme.query.with_entities(RoomTheme.name).all()}
    for name, desc, ref_img, colors_list, rec_room, style_tag in ROOM_THEMES_DATA:
        if name not in existing_themes:
            db.session.add(
                RoomTheme(
                    name=name,
                    description=desc,
                    reference_image=ref_img,
                    suggested_colors_json=json.dumps(colors_list),
                    recommended_room=rec_room,
                    style_tag=style_tag,
                )
            )

    # Seed Default Admin Account from environment config
    admin_email = current_app.config["ADMIN_EMAIL"].strip().lower()
    if not User.query.filter_by(email=admin_email).first():
        admin = User(
            full_name=current_app.config["ADMIN_FULL_NAME"],
            email=admin_email,
            role="admin",
            is_active_account=True,
        )
        admin.set_password(current_app.config["ADMIN_PASSWORD"])
        db.session.add(admin)

    db.session.commit()
