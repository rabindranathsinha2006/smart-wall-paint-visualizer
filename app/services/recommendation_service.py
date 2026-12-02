from app.models import PaintColor


# Rule-based interior design colour mapping
# Rules map (room_type, style, mood, preference) to curated shade names + rationale.
EXACT_COMBOS = {
    ("Bedroom", "Minimalist", "Calm"): (
        ["Sage Green", "Warm Beige", "Ivory White"],
        "Soft botanical sage reduces visual fatigue while warm beige and ivory preserve airy Nordic serenity.",
    ),
    ("Living Room", "Luxury", "Elegant"): (
        ["Charcoal Grey", "Champagne Beige", "Soft Gold"],
        "Deep architectural charcoal creates gallery-grade contrast alongside champagne beige and burnished gold.",
    ),
    ("Kitchen", "Minimalist", "Fresh"): (
        ["Mint Green", "Cream White", "Light Grey"],
        "Crisp herbaceous mint and cream white amplify natural daylight for an inviting, hygienic culinary space.",
    ),
    ("Kitchen", "Nature-Inspired", "Fresh"): (
        ["Mint Green", "Cream White", "Olive Grove"],
        "Fresh kitchen greens layered with butter-cream white feel organic, clean, and welcoming.",
    ),
}

MOOD_POOLS = {
    "Calm": ["Sage Green", "Ocean Breeze", "Powder Blue", "Oatmeal Cashmere", "Seafoam Whisper", "Ivory White"],
    "Energetic": ["Terracotta", "Burnt Saffron", "Coral Blossom", "Royal Cobalt", "Warm Ochre", "Cream White"],
    "Warm": ["Sienna Clay", "Warm Beige", "Sandstone", "Dusty Rose", "Almond Latte", "Champagne Beige"],
    "Elegant": ["Charcoal Grey", "Obsidian Velvet", "Champagne Beige", "Soft Gold", "Alabaster Silk", "Midnight Indigo"],
    "Fresh": ["Mint Green", "Cream White", "Light Grey", "Powder Blue", "Porcelain Mist", "Olive Grove"],
}

STYLE_POOLS = {
    "Modern": ["Light Grey", "Concrete Loft", "Charcoal Grey", "Alabaster Silk", "Graphite Mist"],
    "Minimalist": ["Chalk Linen", "Ivory White", "Warm Beige", "Pebble Ash", "Sage Green"],
    "Luxury": ["Obsidian Velvet", "Emerald Velvet", "Champagne Beige", "Soft Gold", "Midnight Indigo"],
    "Classic": ["Ivory White", "Cream White", "Sandstone", "Forest Green", "Blush Clay"],
    "Nature-Inspired": ["Sage Green", "Olive Grove", "Moss Canopy", "Terracotta", "Raw Umber"],
}

PREFERENCE_CATEGORIES = {
    "Light": {"Elegant Whites", "Soft Pastels", "Warm Neutrals"},
    "Neutral": {"Warm Neutrals", "Modern Greys", "Elegant Whites"},
    "Dark": {"Luxury Dark Shades", "Earthy Colours"},
    "Bold": {"Bold Accent Colours", "Earthy Colours", "Ocean Blues", "Romantic Pinks"},
}

ROOM_BOOST = {
    "Living Room": ["Warm Beige", "Alabaster Silk", "Charcoal Grey", "Sienna Clay"],
    "Bedroom": ["Sage Green", "Dusty Rose", "Soft Lavender", "Oatmeal Cashmere"],
    "Kitchen": ["Mint Green", "Cream White", "Light Grey", "Olive Grove"],
    "Bathroom": ["Powder Blue", "Seafoam Whisper", "Porcelain Mist", "Aegean Teal"],
    "Dining Room": ["Sandstone", "Terracotta", "Forest Green", "Espresso Noir"],
}


def get_smart_recommendations(
    room_type: str = "Living Room",
    style: str = "Minimalist",
    mood: str = "Calm",
    preference: str = "Neutral",
) -> dict:
    """
    Rule-based Smart Colour Recommendation Engine.
    Combines room ergonomics, design style, desired mood, and tonal preference
    to select 3 primary palette colours and 3 complementary accents from SQLite.
    """
    all_colors = PaintColor.query.all()
    by_name = {c.name: c for c in all_colors}

    # Check exact signature combinations first
    exact = EXACT_COMBOS.get((room_type, style, mood))
    if not exact and mood == "Fresh" and room_type == "Kitchen":
        exact = (
            ["Mint Green", "Cream White", "Light Grey"],
            "Fresh botanical mint paired with cream white and light grey brings bright culinary clarity.",
        )

    scored: list[tuple[int, PaintColor]] = []
    mood_set = set(MOOD_POOLS.get(mood, []))
    style_set = set(STYLE_POOLS.get(style, []))
    pref_cats = PREFERENCE_CATEGORIES.get(preference, set())
    room_set = set(ROOM_BOOST.get(room_type, []))

    for color in all_colors:
        score = 0
        if color.name in mood_set:
            score += 4
        if color.name in style_set:
            score += 3
        if color.category in pref_cats:
            score += 3
        if color.name in room_set or room_type.lower() in color.suggested_room.lower():
            score += 2
        scored.append((score, color))

    scored.sort(key=lambda item: (-item[0], item[1].name))

    if exact:
        primary_names, rationale = exact
        primary_colors = [by_name[n] for n in primary_names if n in by_name]
        # Top up if any seeded name was removed by admin
        used_ids = {c.id for c in primary_colors}
        for _, c in scored:
            if len(primary_colors) >= 3:
                break
            if c.id not in used_ids:
                primary_colors.append(c)
                used_ids.add(c.id)
    else:
        primary_colors = [c for _, c in scored[:3]]
        rationale = (
            f"Rule-based match for a {mood.lower()} {room_type.lower()} in a {style.lower()} style "
            f"favouring {preference.lower()} tones."
        )

    used_ids = {c.id for c in primary_colors}
    complementary_shades = []
    for _, c in scored:
        if c.id not in used_ids:
            complementary_shades.append(c)
        if len(complementary_shades) >= 3:
            break

    return {
        "inputs": {
            "room_type": room_type,
            "style": style,
            "mood": mood,
            "preference": preference,
        },
        "rationale": rationale,
        "recommended_colors": [c.to_dict() for c in primary_colors],
        "complementary_shades": [c.to_dict() for c in complementary_shades],
    }
