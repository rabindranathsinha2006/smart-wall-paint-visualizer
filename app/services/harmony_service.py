import colorsys
from app.models import PaintColor


def hex_to_rgb(hex_code: str) -> tuple[int, int, int]:
    h = hex_code.lstrip("#")
    if len(h) != 6:
        return (155, 175, 145)
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(r)))),
        max(0, min(255, int(round(g)))),
        max(0, min(255, int(round(b)))),
    )


def _hsl_shift(hex_code: str, hue_delta_deg: float = 0.0, light_delta: float = 0.0, sat_delta: float = 0.0) -> str:
    r, g, b = [c / 255.0 for c in hex_to_rgb(hex_code)]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    nh = (h + hue_delta_deg / 360.0) % 1.0
    nl = max(0.12, min(0.92, l + light_delta))
    ns = max(0.08, min(0.95, s + sat_delta))
    nr, ng, nb = colorsys.hls_to_rgb(nh, nl, ns)
    return rgb_to_hex(nr * 255, ng * 255, nb * 255)


def _closest_paint_color(target_hex: str, all_colors: list[PaintColor]) -> PaintColor | None:
    if not all_colors:
        return None
    tr, tg, tb = hex_to_rgb(target_hex)
    best = None
    best_dist = float("inf")
    for c in all_colors:
        cr, cg, cb = hex_to_rgb(c.hex_code)
        dist = (tr - cr) ** 2 + (tg - cg) ** 2 + (tb - cb) ** 2
        if dist < best_dist:
            best_dist = dist
            best = c
    return best


def _swatch_entry(hex_code: str, role_label: str, all_colors: list[PaintColor]) -> dict:
    closest = _closest_paint_color(hex_code, all_colors)
    return {
        "hex": hex_code.upper(),
        "role": role_label,
        "nearest_name": closest.name if closest else hex_code.upper(),
        "nearest_hex": closest.hex_code if closest else hex_code.upper(),
    }


def generate_harmonies(base_hex: str) -> dict:
    """
    Compute Complementary, Analogous, Monochromatic, and Triadic colour combinations
    using HSL colour-wheel theory and match each tone to its nearest studio shade.
    """
    base_hex = base_hex if base_hex.startswith("#") else f"#{base_hex}"
    all_colors = PaintColor.query.all()

    complementary = [
        _swatch_entry(base_hex, "Primary Wall", all_colors),
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=180), "Complementary Accent", all_colors),
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=180, light_delta=0.22, sat_delta=-0.18), "Soft Balance", all_colors),
    ]

    analogous = [
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=-30), "Analogous Left", all_colors),
        _swatch_entry(base_hex, "Primary Wall", all_colors),
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=30), "Analogous Right", all_colors),
    ]

    monochromatic = [
        _swatch_entry(_hsl_shift(base_hex, light_delta=0.22, sat_delta=-0.1), "Light Tint", all_colors),
        _swatch_entry(base_hex, "Base Tone", all_colors),
        _swatch_entry(_hsl_shift(base_hex, light_delta=-0.18, sat_delta=0.05), "Deep Shade", all_colors),
    ]

    triadic = [
        _swatch_entry(base_hex, "Primary Wall", all_colors),
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=120), "Triadic Accent 1", all_colors),
        _swatch_entry(_hsl_shift(base_hex, hue_delta_deg=240), "Triadic Accent 2", all_colors),
    ]

    return {
        "base_hex": base_hex.upper(),
        "complementary": complementary,
        "analogous": analogous,
        "monochromatic": monochromatic,
        "triadic": triadic,
    }
