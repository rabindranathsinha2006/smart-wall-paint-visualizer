import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def generate_seamless_patterns(patterns_dir: str) -> None:
    """Generate 12 crisp seamless tileable wallpaper and texture PNGs if missing."""
    os.makedirs(patterns_dir, exist_ok=True)
    size = 256

    generators = {
        "pattern_floral.png": _gen_floral,
        "pattern_geometric.png": _gen_geometric,
        "pattern_abstract.png": _gen_abstract,
        "pattern_brick.png": _gen_brick,
        "pattern_marble.png": _gen_marble,
        "pattern_wood.png": _gen_wood,
        "pattern_concrete.png": _gen_concrete,
        "pattern_minimalist.png": _gen_minimalist_linen,
        "pattern_nature.png": _gen_nature_leaves,
        "pattern_luxury.png": _gen_luxury_artdeco,
        "pattern_terrazzo.png": _gen_terrazzo,
        "pattern_fluted.png": _gen_fluted,
    }

    for filename, fn in generators.items():
        path = os.path.join(patterns_dir, filename)
        if not os.path.exists(path):
            img = fn(size)
            img.save(path, format="PNG")


def _gen_floral(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (245, 241, 234))
    draw = ImageDraw.Draw(img)
    centers = [(64, 64), (192, 64), (128, 192), (0, 192), (256, 192)]
    for cx, cy in centers:
        # Stem & leaves
        draw.arc([cx - 30, cy - 10, cx + 30, cy + 70], 220, 320, fill=(134, 156, 122), width=3)
        draw.ellipse([cx - 32, cy + 16, cx - 8, cy + 32], fill=(155, 175, 145))
        draw.ellipse([cx + 8, cy + 20, cx + 32, cy + 36], fill=(140, 162, 130))
        # Petals
        for angle in range(0, 360, 60):
            rad = math.radians(angle)
            px = cx + math.cos(rad) * 16
            py = cy + math.sin(rad) * 16
            draw.ellipse([px - 11, py - 11, px + 11, py + 11], fill=(214, 168, 152))
        draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(195, 166, 107))
    return img


def _gen_geometric(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (242, 236, 226))
    draw = ImageDraw.Draw(img)
    step = 64
    for y in range(0, size, step):
        for x in range(0, size, step):
            draw.polygon(
                [(x + step // 2, y + 4), (x + step - 4, y + step // 2), (x + step // 2, y + step - 4), (x + 4, y + step // 2)],
                outline=(180, 152, 108),
                width=2,
            )
            draw.line([(x, y), (x + step, y + step)], fill=(215, 204, 186), width=1)
            draw.line([(x + step, y), (x, y + step)], fill=(215, 204, 186), width=1)
    return img


def _gen_abstract(size: int) -> Image.Image:
    rng = np.random.default_rng(42)
    arr = np.full((size, size, 3), [244, 240, 233], dtype=np.uint8)
    img = Image.fromarray(arr)
    draw = ImageDraw.Draw(img)
    palette = [(199, 123, 90), (155, 175, 145), (218, 203, 182), (195, 166, 107)]
    for i in range(14):
        x = int(rng.integers(10, size - 40))
        y = int(rng.integers(10, size - 40))
        w = int(rng.integers(24, 72))
        h = int(rng.integers(18, 56))
        col = palette[i % len(palette)]
        draw.rounded_rectangle([x, y, x + w, y + h], radius=16, fill=col)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    return img


def _gen_brick(size: int) -> Image.Image:
    rng = np.random.default_rng(11)
    img = Image.new("RGB", (size, size), (218, 212, 202))
    draw = ImageDraw.Draw(img)
    bh = 32
    bw = 64
    for row in range(size // bh):
        offset = (bw // 2) if row % 2 else 0
        for col in range(-1, size // bw + 1):
            x0 = col * bw + offset + 3
            y0 = row * bh + 3
            x1 = x0 + bw - 6
            y1 = y0 + bh - 6
            tone = int(rng.integers(-14, 14))
            color = (
                max(0, min(255, 178 + tone)),
                max(0, min(255, 104 + tone)),
                max(0, min(255, 78 + tone)),
            )
            draw.rounded_rectangle([x0, y0, x1, y1], radius=3, fill=color)
    return img


def _gen_marble(size: int) -> Image.Image:
    y, x = np.mgrid[0:size, 0:size]
    nx = x / size * 2 * np.pi
    ny = y / size * 2 * np.pi
    vein = np.sin(nx * 2 + np.sin(ny * 3) * 1.4) + 0.5 * np.cos(ny * 4 - nx)
    vein = np.abs(vein)
    sharp = np.exp(-vein * 7.5)
    base = np.full((size, size, 3), [245, 243, 239], dtype=np.float32)
    vein_col = np.array([172, 166, 158], dtype=np.float32)
    gold_vein = np.exp(-np.abs(np.sin(nx + ny * 2 + 0.7)) * 18.0) * 0.35
    out = base * (1 - sharp[..., None] * 0.45) + vein_col * (sharp[..., None] * 0.45)
    out = out * (1 - gold_vein[..., None]) + np.array([195, 166, 107]) * gold_vein[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def _gen_wood(size: int) -> Image.Image:
    y, x = np.mgrid[0:size, 0:size]
    grain = np.sin(x * 0.25 + np.sin(y * 0.05) * 3.0) * 0.5 + 0.5
    plank = (x % 64 < 2).astype(np.float32)
    r = 192 - grain * 26 - plank * 35
    g = 152 - grain * 24 - plank * 30
    b = 112 - grain * 18 - plank * 24
    arr = np.stack([r, g, b], axis=-1)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _gen_concrete(size: int) -> Image.Image:
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 7, (size, size)).astype(np.float32)
    y, x = np.mgrid[0:size, 0:size]
    cloud = np.sin(x / size * 2 * np.pi) * np.cos(y / size * 2 * np.pi) * 8.0
    val = np.clip(186 + noise + cloud, 130, 225)
    arr = np.stack([val, val - 2, val - 5], axis=-1).astype(np.uint8)
    return Image.fromarray(arr).filter(ImageFilter.GaussianBlur(radius=0.6))


def _gen_minimalist_linen(size: int) -> Image.Image:
    y, x = np.mgrid[0:size, 0:size]
    weave = (np.sin(x * np.pi / 4) * 0.5 + np.sin(y * np.pi / 4) * 0.5) * 4.5
    base = 238 + weave
    arr = np.stack([base, base - 4, base - 10], axis=-1)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _gen_nature_leaves(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (236, 240, 232))
    draw = ImageDraw.Draw(img)
    for row in range(0, size, 64):
        for col in range(0, size, 64):
            cx, cy = col + 32, row + 32
            draw.line([(cx, row + 6), (cx, row + 58)], fill=(120, 144, 112), width=2)
            draw.ellipse([cx - 22, cy - 16, cx - 2, cy - 2], fill=(155, 175, 145))
            draw.ellipse([cx + 2, cy + 2, cx + 22, cy + 16], fill=(138, 160, 128))
            draw.ellipse([cx - 20, cy + 8, cx - 2, cy + 20], fill=(170, 188, 160))
    return img


def _gen_luxury_artdeco(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), (42, 46, 50))
    draw = ImageDraw.Draw(img)
    gold = (195, 166, 107)
    step = 64
    for y in range(0, size + step, step):
        for x in range(0, size + step, step):
            for r in (28, 20, 12):
                draw.arc([x - r, y - r, x + r, y + r], 180, 360, fill=gold, width=2)
    return img


def _gen_terrazzo(size: int) -> Image.Image:
    rng = np.random.default_rng(99)
    img = Image.new("RGB", (size, size), (242, 238, 230))
    draw = ImageDraw.Draw(img)
    chips = [(199, 123, 90), (155, 175, 145), (195, 166, 107), (120, 116, 110), (218, 198, 176)]
    for i in range(65):
        cx = int(rng.integers(8, size - 8))
        cy = int(rng.integers(8, size - 8))
        pts = []
        for a in range(0, 360, 72):
            rad = math.radians(a + int(rng.integers(-15, 15)))
            dist = int(rng.integers(4, 12))
            pts.append((cx + math.cos(rad) * dist, cy + math.sin(rad) * dist))
        draw.polygon(pts, fill=chips[i % len(chips)])
    return img


def _gen_fluted(size: int) -> Image.Image:
    x = np.arange(size)[None, :]
    wave = np.sin(x / 16.0 * 2 * np.pi) * 14.0
    val = np.repeat(222 + wave, size, axis=0)
    arr = np.stack([val, val - 5, val - 12], axis=-1)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def render_architectural_room(
    width: int,
    height: int,
    wall_hex: str = "#EFECE6",
    accent_wall_hex: str = "#E4DFD5",
    room_kind: str = "living",
) -> Image.Image:
    """
    Generate a clean, photorealistic-style architectural interior photograph/render
    with realistic window daylight gradients, ambient occlusion shadows, oak floor,
    baseboards, and curated minimalist furniture.
    """
    w, h = width, height
    wr, wg, wb = _hex_to_rgb(wall_hex)
    ar, ag, ab = _hex_to_rgb(accent_wall_hex)

    # Create subtle plaster texture and directional window lighting across walls
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(2026)
    plaster = rng.normal(0, 1.8, (h, w))

    # Window light wash coming from top-left toward bottom-right
    light_grad = 1.07 - 0.16 * (xx / w) - 0.08 * (yy / h)
    # Corner ambient occlusion near ceiling and left wall crease
    corner_x = int(w * 0.24)
    ao = np.clip(np.abs(xx - corner_x) / 28.0, 0.86, 1.0)
    ceil_y = int(h * 0.08)
    ceil_ao = np.clip((yy - ceil_y) / 26.0, 0.88, 1.0)
    shading = light_grad * ao * ceil_ao

    arr = np.zeros((h, w, 3), dtype=np.float32)
    left_mask = xx < corner_x
    arr[~left_mask, 0] = wr * shading[~left_mask] + plaster[~left_mask]
    arr[~left_mask, 1] = wg * shading[~left_mask] + plaster[~left_mask]
    arr[~left_mask, 2] = wb * shading[~left_mask] + plaster[~left_mask]

    arr[left_mask, 0] = ar * (shading[left_mask] * 0.94) + plaster[left_mask]
    arr[left_mask, 1] = ag * (shading[left_mask] * 0.94) + plaster[left_mask]
    arr[left_mask, 2] = ab * (shading[left_mask] * 0.94) + plaster[left_mask]

    # Ceiling strip
    ceil_mask = yy < ceil_y
    arr[ceil_mask] = np.array([247, 245, 241], dtype=np.float32)

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)

    floor_y = int(h * 0.74)

    # Baseboard
    draw.rectangle([0, floor_y - int(h * 0.025), w, floor_y], fill=(242, 239, 233))
    draw.line([(0, floor_y - int(h * 0.025)), (w, floor_y - int(h * 0.025))], fill=(214, 208, 198), width=2)

    # Oak hardwood floor with perspective plank lines
    draw.rectangle([0, floor_y, w, h], fill=(198, 168, 132))
    for i in range(1, 10):
        py = floor_y + int((h - floor_y) * (i / 10.0) ** 1.25)
        draw.line([(0, py), (w, py)], fill=(176, 145, 109), width=2)
    for k in range(-3, 12):
        x_top = int(w * (k / 9.0))
        x_bot = int((x_top - w * 0.35) * 1.45 + w * 0.35)
        draw.line([(x_top, floor_y), (x_bot, h)], fill=(182, 152, 118), width=1)

    # Soft sunlight window beam on left wall
    window_poly = [(int(w * 0.04), int(h * 0.16)), (int(w * 0.18), int(h * 0.19)), (int(w * 0.18), int(h * 0.62)), (int(w * 0.04), int(h * 0.65))]
    draw.polygon(window_poly, fill=(246, 244, 238), outline=(212, 204, 192), width=4)
    draw.line([(int(w * 0.11), int(h * 0.175)), (int(w * 0.11), int(h * 0.635))], fill=(218, 212, 202), width=3)

    if room_kind == "living":
        # Framed minimalist gallery art on main wall
        ax0, ay0, ax1, ay1 = int(w * 0.44), int(h * 0.21), int(w * 0.60), int(h * 0.44)
        draw.rectangle([ax0 + 6, ay0 + 8, ax1 + 6, ay1 + 8], fill=(180, 174, 164))
        draw.rectangle([ax0, ay0, ax1, ay1], fill=(248, 246, 241), outline=(92, 74, 58), width=5)
        draw.ellipse([ax0 + 30, ay0 + 28, ax1 - 30, ay1 - 35], fill=(199, 123, 90))
        draw.arc([ax0 + 25, ay0 + 50, ax1 - 25, ay1 - 15], 190, 350, fill=(37, 37, 37), width=3)

        # Second frame
        bx0, by0, bx1, by1 = int(w * 0.63), int(h * 0.24), int(w * 0.76), int(h * 0.44)
        draw.rectangle([bx0 + 6, by0 + 8, bx1 + 6, by1 + 8], fill=(180, 174, 164))
        draw.rectangle([bx0, by0, bx1, by1], fill=(248, 246, 241), outline=(92, 74, 58), width=5)
        draw.rectangle([bx0 + 24, by0 + 26, bx1 - 24, by1 - 26], fill=(155, 175, 145))

        # Rug
        draw.polygon(
            [(int(w * 0.26), int(h * 0.80)), (int(w * 0.90), int(h * 0.80)), (int(w * 0.96), int(h * 0.98)), (int(w * 0.20), int(h * 0.98))],
            fill=(232, 224, 212),
            outline=(210, 200, 186),
        )

        # Luxury bouclé sofa
        sx0, sy0, sx1, sy1 = int(w * 0.34), int(h * 0.56), int(w * 0.84), int(h * 0.78)
        draw.rounded_rectangle([sx0, sy0, sx1, sy1], radius=18, fill=(238, 232, 222), outline=(208, 200, 188), width=2)
        draw.rounded_rectangle([sx0 + 18, sy0 + 44, sx1 - 18, sy1 - 10], radius=12, fill=(245, 241, 234))
        # Cushions
        draw.rounded_rectangle([sx0 + 28, sy0 + 18, sx0 + 92, sy0 + 68], radius=10, fill=(199, 123, 90))
        draw.rounded_rectangle([sx1 - 92, sy0 + 18, sx1 - 28, sy0 + 68], radius=10, fill=(155, 175, 145))
        # Sofa legs
        draw.rectangle([sx0 + 26, sy1, sx0 + 36, sy1 + 16], fill=(92, 74, 56))
        draw.rectangle([sx1 - 36, sy1, sx1 - 26, sy1 + 16], fill=(92, 74, 56))

        # Travertine coffee table
        tx0, ty0, tx1, ty1 = int(w * 0.44), int(h * 0.80), int(w * 0.74), int(h * 0.89)
        draw.rounded_rectangle([tx0, ty0, tx1, ty1], radius=12, fill=(224, 214, 198), outline=(196, 184, 166), width=2)
        draw.rectangle([tx0 + 35, ty1, tx0 + 60, ty1 + 24], fill=(208, 196, 178))
        draw.rectangle([tx1 - 60, ty1, tx1 - 35, ty1 + 24], fill=(208, 196, 178))

        # Potted olive tree
        px = int(w * 0.89)
        draw.ellipse([px - 22, floor_y - 42, px + 22, floor_y + 12], fill=(192, 128, 98))
        draw.line([(px, floor_y - 40), (px, floor_y - 165)], fill=(104, 86, 68), width=5)
        for ox, oy, r in [(-24, -140, 26), (22, -152, 24), (0, -182, 28), (-16, -110, 20), (20, -120, 20)]:
            draw.ellipse([px + ox - r, floor_y + oy - r, px + ox + r, floor_y + oy + r], fill=(124, 146, 114))

    elif room_kind == "bedroom":
        # Platform oak bed
        bx0, by0, bx1, by1 = int(w * 0.36), int(h * 0.48), int(w * 0.82), int(h * 0.82)
        draw.rounded_rectangle([bx0, by0, bx1, by0 + int(h * 0.14)], radius=10, fill=(168, 134, 98))
        draw.rounded_rectangle([bx0 + 10, by0 + int(h * 0.08), bx1 - 10, by1], radius=14, fill=(246, 243, 237), outline=(212, 204, 192), width=2)
        # Pillows
        draw.rounded_rectangle([bx0 + 30, by0 + 28, int(w * 0.58), by0 + 78], radius=10, fill=(232, 224, 210))
        draw.rounded_rectangle([int(w * 0.60), by0 + 28, bx1 - 30, by0 + 78], radius=10, fill=(232, 224, 210))
        # Throw blanket
        draw.rounded_rectangle([bx0 + 12, by0 + int(h * 0.19), bx1 - 12, by1 - 8], radius=10, fill=(155, 175, 145))
        # Pendant lamp
        lx = int(w * 0.87)
        draw.line([(lx, 0), (lx, int(h * 0.38))], fill=(60, 60, 60), width=2)
        draw.chord([lx - 26, int(h * 0.35), lx + 26, int(h * 0.43)], 180, 360, fill=(195, 166, 107))

    else:  # dining / kitchen
        # Minimalist pendant & dining table
        cx = int(w * 0.58)
        draw.line([(cx, 0), (cx, int(h * 0.25))], fill=(45, 45, 45), width=3)
        draw.ellipse([cx - 56, int(h * 0.22), cx + 56, int(h * 0.29)], fill=(235, 226, 210), outline=(195, 166, 107), width=3)
        # Table
        draw.rounded_rectangle([int(w * 0.36), int(h * 0.62), int(w * 0.82), int(h * 0.67)], radius=8, fill=(154, 118, 84))
        draw.rectangle([int(w * 0.43), int(h * 0.67), int(w * 0.46), int(h * 0.86)], fill=(134, 100, 70))
        draw.rectangle([int(w * 0.72), int(h * 0.67), int(w * 0.75), int(h * 0.86)], fill=(134, 100, 70))
        # Ceramic vase
        draw.ellipse([cx - 16, int(h * 0.55), cx + 16, int(h * 0.62)], fill=(199, 123, 90))

    return img


def generate_showcase_images(images_dir: str) -> None:
    """Generate luxury showcase room images for landing page, themes, and sample rooms."""
    os.makedirs(images_dir, exist_ok=True)
    specs = {
        "hero_original.png": (1280, 720, "#EFECE6", "#E5DFD3", "living"),
        "hero_painted.png": (1280, 720, "#9CAF88", "#D8C3A5", "living"),
        "sample_living.png": (1080, 720, "#F3EFE8", "#E6DFD3", "living"),
        "sample_bedroom.png": (1080, 720, "#F5F2EB", "#EAE4D8", "bedroom"),
        "sample_dining.png": (1080, 720, "#EFECE4", "#E2DBD0", "dining"),
        "theme_scandinavian.png": (800, 540, "#EAE6DF", "#D8E0D4", "living"),
        "theme_luxury.png": (800, 540, "#36454F", "#C3A66B", "living"),
        "theme_earthy.png": (800, 540, "#C77B5A", "#D8C3A5", "living"),
        "theme_coastal.png": (800, 540, "#87CEEB", "#F5F2EB", "bedroom"),
        "theme_contemporary.png": (800, 540, "#D8C3A5", "#9BAF91", "dining"),
        "theme_classic.png": (800, 540, "#F8F6F1", "#C2B280", "living"),
        "theme_bohemian.png": (800, 540, "#C76B4A", "#DCAE96", "bedroom"),
        "theme_minimal_white.png": (800, 540, "#F9F8F4", "#EFECE6", "living"),
        "theme_industrial.png": (800, 540, "#5B6166", "#8A7F75", "dining"),
        "theme_pastel.png": (800, 540, "#DCAE96", "#C8A2C8", "bedroom"),
    }
    for filename, (w, h, main_hex, side_hex, kind) in specs.items():
        path = os.path.join(images_dir, filename)
        if not os.path.exists(path):
            img = render_architectural_room(w, h, main_hex, side_hex, kind)
            img.save(path, format="PNG")
