"""Generate high-resolution painterly anime textures for kuro_cat and buchi_cat.

UV Convention (matches scripts/build_cats.py exactly):
- Head / Body: front-centered equirectangular spherical mapping.
  Blender space: +X = viewer right (cat left), -Y = front (towards camera), +Z = up.
  u = 0.5 + atan2(dx, -dy) / (2*pi)   (u=0.5 is front, u=0.75 is +X, u=0.25 is -X, u=0/1 is back)
  v = 0.5 + asin(dz) / pi             (v=0.5 is equator, v=1.0 is top, v=0.0 is bottom)
  In image pixel space (row 0 = top):
  v = 1.0 - (y + 0.5) / H
  u = (x + 0.5) / W
- Tail: cylindrical mapping along tail length.
  u = around tail, v = 0 (base) -> 1 (tip).
- Eye: planar [0, 1] x [0, 1] mapping onto curved oval eye mesh.
"""

from __future__ import annotations

import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures")
SIZE = 1024  # Crisp 1024x1024 for fast mobile WebGL + painterly detail (eyes 1024x1024)


def _hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _make_sphere_dirs(h: int, w: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return unit direction arrays (dx, dy, dz) and (u, v) for equirectangular texture."""
    xs = (np.arange(w, dtype=np.float32) + 0.5) / w
    ys = 1.0 - (np.arange(h, dtype=np.float32) + 0.5) / h
    u, v = np.meshgrid(xs, ys)
    az = (u - 0.5) * (2.0 * math.pi)
    el = (v - 0.5) * math.pi
    cos_el = np.cos(el)
    dx = np.sin(az) * cos_el
    dy = -np.cos(az) * cos_el
    dz = np.sin(el)
    return dx, dy, dz, u, v


def _fbm_noise(h: int, w: int, seed: int = 42, scales: tuple[int, ...] = (16, 48, 128), stretch_y: float = 2.0) -> np.ndarray:
    """Fast smooth tileable-ish plush fur brushstroke noise in [-1, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    weight = 0.0
    for idx, s in enumerate(scales):
        amp = 0.55 ** idx
        gh = max(4, int(s * stretch_y))
        gw = max(4, s)
        small = rng.normal(0.0, 1.0, (gh, gw)).astype(np.float32)
        # Tile horizontally for seamless wrap
        small[:, -1] = small[:, 0]
        img = Image.fromarray(((small * 0.25 + 0.5).clip(0, 1) * 255).astype(np.uint8), mode="L")
        img = img.resize((w, h), resample=Image.BICUBIC)
        arr = (np.asarray(img, dtype=np.float32) / 255.0 - 0.5) * 2.0
        acc += arr * amp
        weight += amp
    acc /= weight
    return np.clip(acc * 1.6, -1.0, 1.0)


def _spot_mask(
    dx: np.ndarray, dy: np.ndarray, dz: np.ndarray,
    center: tuple[float, float, float],
    radius: float,
    softness: float = 0.035,
    scale_xyz: tuple[float, float, float] = (1.0, 1.0, 1.0),
    noise: np.ndarray | None = None,
    noise_amp: float = 0.025,
) -> np.ndarray:
    """Smooth organic elliptical patch on the unit sphere (zero seam artifacts!)."""
    cx, cy, cz = center
    norm = math.sqrt(cx*cx + cy*cy + cz*cz)
    cx, cy, cz = cx / norm, cy / norm, cz / norm
    ex = (dx - cx) / scale_xyz[0]
    ey = (dy - cy) / scale_xyz[1]
    ez = (dz - cz) / scale_xyz[2]
    dist = np.sqrt(ex*ex + ey*ey + ez*ez)
    if noise is not None:
        dist = dist + noise * noise_amp
    return 1.0 - _smoothstep(radius - softness, radius + softness, dist)


def _blend(base: np.ndarray, color: np.ndarray, mask: np.ndarray) -> np.ndarray:
    m = np.clip(mask, 0.0, 1.0)[..., None]
    return base * (1.0 - m) + color[None, None, :] * m


def _save_rgb(arr: np.ndarray, filename: str) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    img = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB")
    path = os.path.join(OUT_DIR, filename)
    img.save(path, optimize=True)
    print(f"Saved {path} ({img.size[0]}x{img.size[1]})")


def _draw_cheek_blush_overlay(
    dx: np.ndarray, dy: np.ndarray, dz: np.ndarray,
    img_rgb: np.ndarray,
    centers: list[tuple[float, float, float]],
    blush_color_hex: str = "#FF86A6",
    stroke_color_hex: str = "#E85A84",
    radius: float = 0.145,
    alpha: float = 0.72,
) -> np.ndarray:
    """Paint soft round anime cheek blush + cute slanted blush lines directly on sphere."""
    blush_c = _hex_to_rgb(blush_color_hex)
    stroke_c = _hex_to_rgb(stroke_color_hex)
    out = img_rgb.copy()
    for (cx, cy, cz) in centers:
        # Soft radial blush circle
        m = _spot_mask(dx, dy, dz, (cx, cy, cz), radius=radius, softness=0.055, scale_xyz=(1.08, 1.0, 0.82))
        out = _blend(out, blush_c, m * alpha)
        # Inner rosy core
        m2 = _spot_mask(dx, dy, dz, (cx, cy, cz), radius=radius * 0.58, softness=0.045, scale_xyz=(1.08, 1.0, 0.82))
        out = _blend(out, stroke_c, m2 * (alpha * 0.25))
    return out


def _add_cheek_hashmarks(img_rgb: np.ndarray, points_uv: list[tuple[float, float]], color_hex: str = "#DF5580") -> np.ndarray:
    """Add crisp tiny diagonal anime blush lines matching the hand-drawn cheeks in 8054.jpg."""
    h, w, _ = img_rgb.shape
    base = Image.fromarray((np.clip(img_rgb, 0.0, 1.0) * 255.0).astype(np.uint8), mode="RGB").convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    c = tuple(int(v * 255) for v in _hex_to_rgb(color_hex)) + (165,)
    for (u, v) in points_uv:
        cx = u * w
        cy = (1.0 - v) * h
        for dx_px in (-9, 0, 9):
            x0 = cx + dx_px - 3
            y0 = cy + 8
            x1 = cx + dx_px + 4
            y1 = cy - 8
            draw.line((x0, y0, x1, y1), fill=c, width=4)
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=0.8))
    comp = Image.alpha_composite(base, overlay).convert("RGB")
    return np.asarray(comp, dtype=np.float32) / 255.0


def generate_fur_bump() -> None:
    """Soft silky velvety plush fur bump map (subtle, tactile, zero horizontal banding)."""
    noise = _fbm_noise(SIZE, SIZE, seed=101, scales=(20, 56, 128), stretch_y=1.15)
    hmap = np.clip(0.5 + noise * 0.24, 0.0, 1.0)
    rgb = np.repeat(hmap[..., None], 3, axis=2)
    _save_rgb(rgb, "fur_bump.png")


def generate_mouth_open() -> None:
    """Cute anime open cat meow mouth texture (dark outline, soft red-pink interior, cute tongue)."""
    s = 512
    img = Image.new("RGBA", (s, s), (66, 32, 36, 255))
    draw = ImageDraw.Draw(img)
    # Soft dark warm interior filling background
    draw.rectangle([0, 0, s, s], fill=(158, 52, 74, 255))
    # Deeper upper throat shadow
    draw.ellipse([20, -120, s - 20, int(s * 0.62)], fill=(116, 34, 54, 255))
    # Cute plump pink tongue curving up from bottom!
    draw.ellipse([int(s * 0.14), int(s * 0.44), int(s * 0.86), int(s * 1.12)], fill=(255, 146, 174, 255))
    draw.ellipse([int(s * 0.24), int(s * 0.50), int(s * 0.76), int(s * 0.92)], fill=(255, 172, 194, 255))
    # Soft dark warm outline framing the oval
    draw.ellipse([18, 18, s - 18, s - 18], outline=(62, 34, 34, 255), width=28)
    out = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    _save_rgb(out, "mouth_open_albedo.png")


def generate_paw_pad() -> None:
    """Soft mochi-pink paw pad albedo with subtle rosy rim shading."""
    u = (np.arange(512, dtype=np.float32) + 0.5) / 512.0
    v = (np.arange(512, dtype=np.float32) + 0.5) / 512.0
    xx, yy = np.meshgrid(u - 0.5, v - 0.5)
    r = np.sqrt(xx*xx + yy*yy) * 2.0
    center = _hex_to_rgb("#FFB0C4")
    edge = _hex_to_rgb("#F07898")
    t = _smoothstep(0.15, 0.95, r)
    out = center[None, None, :] * (1.0 - t[..., None]) + edge[None, None, :] * t[..., None]
    _save_rgb(out, "paw_pad_albedo.png")


def generate_kuro_textures() -> None:
    dx, dy, dz, u, v = _make_sphere_dirs(SIZE, SIZE)
    noise = _fbm_noise(SIZE, SIZE, seed=7, scales=(14, 36, 96), stretch_y=1.15)

    # Rich velvety charcoal-black (reads clearly in 3D, never flat #000, never washed out grey)
    base_dark = _hex_to_rgb("#282730")
    base_mid = _hex_to_rgb("#373642")
    base_hi = _hex_to_rgb("#494756")

    # Gentle vertical gradient (slightly warmer/lighter on crown and face)
    grad_z = _smoothstep(-0.65, 0.85, dz)
    fur = base_dark[None, None, :] * (1.0 - grad_z[..., None]) + base_mid[None, None, :] * grad_z[..., None]
    fur = np.clip(fur + noise[..., None] * 0.022, 0.0, 1.0)
    face_glow = _spot_mask(dx, dy, dz, (0.0, -1.0, 0.02), radius=0.95, softness=0.55)
    fur = _blend(fur, base_hi, face_glow * 0.24)
    # Creamy-white upright triangle (△) around Konyan-kun's mouth extending ALL THE WAY down to the chin/neck!
    # Apex pointing UP cleanly between lower inner edges of huge eyes at (dx=0.0, dz=-0.14),
    # widening smoothly downward to the neck underside (dz down to -1.0) so it meets the red collar seamlessly.
    apex_z = -0.14
    base_z = -0.68
    t_tri = np.clip((apex_z - dz) / (apex_z - base_z), 0.0, 1.0)
    half_w = 0.028 + 0.34 * t_tri
    # Smoothly widen slightly underneath the chin down to neck
    in_x = 1.0 - _smoothstep(half_w - 0.022, half_w + 0.022, np.abs(dx) + noise * 0.010)
    in_apex = 1.0 - _smoothstep(apex_z - 0.024, apex_z + 0.022, dz + noise * 0.010)
    # Front-to-underside wrap so chin stays white right into the collar!
    in_front = _smoothstep(-0.20, -0.45, dy) + _smoothstep(-0.62, -0.82, dz)
    in_front = np.clip(in_front, 0.0, 1.0)
    muzzle_mask = np.clip(in_x * in_apex * in_front, 0.0, 1.0)
    muzzle_col = np.clip(_hex_to_rgb("#FFF9F2")[None, None, :] + noise[..., None] * 0.012, 0.0, 1.0)
    fur = fur * (1.0 - muzzle_mask[..., None]) + muzzle_col * muzzle_mask[..., None]
    # Soft rosy cheek blushes matching 8054.jpg
    fur = _draw_cheek_blush_overlay(
        dx, dy, dz, fur,
        centers=[(-0.75, -0.60, -0.15), (0.75, -0.60, -0.15)],
        blush_color_hex="#F4779C",
        stroke_color_hex="#DE507A",
        radius=0.14,
        alpha=0.78,
    )
    blush_uvs = []
    for cx, cy, cz in [(-0.75, -0.60, -0.15), (0.75, -0.60, -0.15)]:
        n = math.sqrt(cx*cx + cy*cy + cz*cz)
        bu = 0.5 + math.atan2(cx/n, -cy/n) / (2.0 * math.pi)
        bv = 0.5 + math.asin(cz/n) / math.pi
        blush_uvs.append((bu, bv))
    fur = _add_cheek_hashmarks(fur, blush_uvs, color_hex="#FFA5BD")
    chin = _spot_mask(dx, dy, dz, (0.0, -0.55, -0.82), radius=0.55, softness=0.35)
    fur = _blend(fur, _hex_to_rgb("#1F1E26"), chin * 0.30)
    _save_rgb(fur, "kuro_head_albedo.png")

    # Body albedo
    b_noise = _fbm_noise(SIZE, SIZE, seed=11, scales=(12, 32, 84), stretch_y=1.15)
    body = base_dark[None, None, :] * (1.0 - grad_z[..., None]) + base_mid[None, None, :] * grad_z[..., None]
    body = np.clip(body + b_noise[..., None] * 0.022, 0.0, 1.0)
    back_hi = _spot_mask(dx, dy, dz, (0.0, 0.5, 0.6), radius=0.95, softness=0.5)
    body = _blend(body, base_hi, back_hi * 0.22)
    belly_ao = _spot_mask(dx, dy, dz, (0.0, -0.2, -1.0), radius=0.72, softness=0.4)
    body = _blend(body, _hex_to_rgb("#1D1C24"), belly_ao * 0.35)
    _save_rgb(body, "kuro_body_albedo.png")

    # Tail albedo: charcoal with distinct wavy creamy-white tip (faithful to 8054.jpg!)
    tu = u
    tv = v
    t_noise = _fbm_noise(SIZE, SIZE, seed=19, scales=(12, 32, 96), stretch_y=1.2)
    tail = base_dark[None, None, :] * 0.45 + base_mid[None, None, :] * 0.55
    tail = np.clip(tail + t_noise[..., None] * 0.022, 0.0, 1.0)
    wave = 0.055 * np.sin(tu * 2.0 * math.pi * 4.0) + 0.015 * t_noise
    tip_mask = _smoothstep(0.57 + wave, 0.605 + wave, tv)
    cream_white = _hex_to_rgb("#FFF8EF")
    cream_shaded = np.clip(cream_white[None, None, :] + t_noise[..., None] * 0.015, 0.0, 1.0)
    tail = tail * (1.0 - tip_mask[..., None]) + cream_shaded * tip_mask[..., None]
    _save_rgb(tail, "kuro_tail_albedo.png")

    # Leg albedo (512x512): charcoal upper leg fading into cute creamy-white lower foot/sock (v=0 bottom -> v=1 top)
    ls = 512
    lxs = (np.arange(ls, dtype=np.float32) + 0.5) / ls
    lys = 1.0 - (np.arange(ls, dtype=np.float32) + 0.5) / ls
    lu, lv = np.meshgrid(lxs, lys)
    l_noise = _fbm_noise(ls, ls, seed=31, scales=(12, 32, 84), stretch_y=1.2)
    leg = base_dark[None, None, :] * (1.0 - lv[..., None]) + base_mid[None, None, :] * lv[..., None]
    leg = np.clip(leg + l_noise[..., None] * 0.022, 0.0, 1.0)
    leg_wave = 0.018 * np.sin(lu * 2.0 * math.pi * 3.0) + 0.014 * l_noise
    white_mask = 1.0 - _smoothstep(0.35 + leg_wave, 0.40 + leg_wave, lv)
    white_fur = np.clip(cream_white[None, None, :] + l_noise[..., None] * 0.012, 0.0, 1.0)
    leg = leg * (1.0 - white_mask[..., None]) + white_fur * white_mask[..., None]
    _save_rgb(leg, "kuro_leg_albedo.png")

    # Kuro Eye: HUGE adorable wide-eyed anime kitten eye (faithful to 8054.jpg without looking like glasses!)
    # Rich dark-espresso outer oval, big soulful glossy dark pupil, luminous lavender-gold lower iris gleam,
    # and big bright sparkling anime catchlights + subtle wide bright side-glint!
    ew, eh = 1024, 1024
    img = Image.new("RGBA", (ew, eh), (20, 17, 26, 255))
    iris = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(iris)
    # Deep velvety dark base with subtle warm charcoal-plum rim
    idraw.ellipse([36, 20, 988, 1004], fill=(24, 21, 32, 255))
    # Luminous pearl-silver crescent glow inside the huge eye (captures the bright wide-eyed magic of 8054.jpg!)
    idraw.ellipse([110, 140, 914, 940], fill=(92, 86, 110, 225))
    idraw.ellipse([160, 270, 864, 920], fill=(166, 158, 184, 225))
    idraw.ellipse([215, 430, 809, 905], fill=(228, 222, 236, 220))
    iris = iris.filter(ImageFilter.GaussianBlur(radius=18))
    img = Image.alpha_composite(img, iris)
    draw = ImageDraw.Draw(img)
    # Crisp dark upper-center pupil (big curious kitten look!)
    draw.ellipse([265, 215, 759, 715], fill=(22, 18, 28, 255))
    # Big shimmering primary white anime catchlight
    draw.ellipse([210, 140, 495, 420], fill=(255, 255, 255, 255))
    # Secondary lower-right sparkle
    draw.ellipse([580, 625, 745, 785], fill=(255, 255, 255, 248))
    # Tiny top-right twinkle
    draw.ellipse([605, 200, 678, 272], fill=(255, 255, 255, 235))
    # Clean crisp dark-espresso outer rim (pure anime wide-eyed sparkle, no glasses ring!)
    draw.ellipse([26, 18, 998, 1006], outline=(18, 15, 24, 255), width=36)
    out = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    _save_rgb(out, "kuro_eye.png")


def generate_buchi_textures() -> None:
    dx, dy, dz, u, v = _make_sphere_dirs(SIZE, SIZE)
    noise = _fbm_noise(SIZE, SIZE, seed=23, scales=(14, 36, 96), stretch_y=1.15)

    cream = _hex_to_rgb("#FFF8EF")
    cream_warm = _hex_to_rgb("#F2E5D5")
    orange = _hex_to_rgb("#E06D2A")
    orange_hi = _hex_to_rgb("#EB813B")
    orange_deep = _hex_to_rgb("#C95B20")

    # Warm creamy white head base with subtle fur texture
    grad_z = _smoothstep(-0.7, 0.8, dz)
    head = cream_warm[None, None, :] * (1.0 - grad_z[..., None]) + cream[None, None, :] * grad_z[..., None]
    head = np.clip(head + noise[..., None] * 0.018, 0.0, 1.0)

    # Orange fur color with gentle painterly warmth
    o_col = orange[None, None, :] * (1.0 - grad_z[..., None] * 0.5) + orange_hi[None, None, :] * (grad_z[..., None] * 0.5)
    o_col = np.clip(o_col + noise[..., None] * 0.032, 0.0, 1.0)

    # Faithful patches matching images/8054.jpg:
    # 1. Large orange patch covering viewer's right ear side & upper-right forehead (+X, -Y, +Z)
    m_forehead_r = _spot_mask(dx, dy, dz, (0.62, -0.58, 0.68), radius=0.66, softness=0.04, scale_xyz=(1.08, 1.05, 0.92), noise=noise, noise_amp=0.025)
    # 2. Extend patch smoothly onto top-right/back-right of head so right ear connects seamlessly
    m_back_r = _spot_mask(dx, dy, dz, (0.65, 0.35, 0.68), radius=0.62, softness=0.04, scale_xyz=(1.1, 1.1, 0.9), noise=noise, noise_amp=0.025)
    # 3. Medium rounded orange patch on viewer's left upper cheek/temple (-X, -Y, +Z)
    m_temple_l = _spot_mask(dx, dy, dz, (-0.78, -0.45, 0.38), radius=0.34, softness=0.035, scale_xyz=(0.95, 1.0, 1.1), noise=noise, noise_amp=0.022)
    # 4. Balanced cozy orange patch on lower back-left of head for charming 360° view
    m_back_l = _spot_mask(dx, dy, dz, (-0.42, 0.86, 0.12), radius=0.42, softness=0.04, scale_xyz=(1.15, 0.95, 0.95), noise=noise, noise_amp=0.025)

    patch_mask = np.clip(np.maximum.reduce([m_forehead_r, m_back_r, m_temple_l, m_back_l]), 0.0, 1.0)
    # Subtle soft rim darkening where orange meets cream
    edge_ring = np.clip(patch_mask * (1.0 - patch_mask) * 4.0, 0.0, 1.0) * 0.25
    head = head * (1.0 - patch_mask[..., None]) + o_col * patch_mask[..., None]
    head = _blend(head, orange_deep, edge_ring)

    # Soft pink cheek blushes matching 8054.jpg
    head = _draw_cheek_blush_overlay(
        dx, dy, dz, head,
        centers=[(-0.68, -0.71, -0.15), (0.68, -0.71, -0.15)],
        blush_color_hex="#FF91AE",
        stroke_color_hex="#E8648A",
        radius=0.145,
        alpha=0.78,
    )
    blush_uvs = []
    for cx, cy, cz in [(-0.68, -0.71, -0.15), (0.68, -0.71, -0.15)]:
        n = math.sqrt(cx*cx + cy*cy + cz*cz)
        bu = 0.5 + math.atan2(cx/n, -cy/n) / (2.0 * math.pi)
        bv = 0.5 + math.asin(cz/n) / math.pi
        blush_uvs.append((bu, bv))
    head = _add_cheek_hashmarks(head, blush_uvs, color_hex="#E65D88")
    _save_rgb(head, "buchi_head_albedo.png")

    # Body albedo with faithful orange spots matching 8054.jpg:
    b_noise = _fbm_noise(SIZE, SIZE, seed=29, scales=(12, 32, 84), stretch_y=1.15)
    body = cream_warm[None, None, :] * (1.0 - grad_z[..., None]) + cream[None, None, :] * grad_z[..., None]
    body = np.clip(body + b_noise[..., None] * 0.018, 0.0, 1.0)
    bo_col = orange[None, None, :] * (1.0 - grad_z[..., None] * 0.5) + orange_hi[None, None, :] * (grad_z[..., None] * 0.5)
    bo_col = np.clip(bo_col + b_noise[..., None] * 0.032, 0.0, 1.0)

    # Viewer's right mid-side flank patch (+X)
    s_right = _spot_mask(dx, dy, dz, (0.92, -0.35, 0.14), radius=0.38, softness=0.04, scale_xyz=(1.0, 1.05, 1.15), noise=b_noise, noise_amp=0.025)
    # Viewer's left lower haunch patch (-X)
    s_left = _spot_mask(dx, dy, dz, (-0.86, -0.38, -0.45), radius=0.40, softness=0.04, scale_xyz=(1.05, 1.05, 1.1), noise=b_noise, noise_amp=0.025)
    # Cute small round orange spot on lower front right-center (+X, -Y, -Z)
    s_front = _spot_mask(dx, dy, dz, (0.28, -0.92, -0.36), radius=0.22, softness=0.03, scale_xyz=(1.0, 1.0, 1.0), noise=b_noise, noise_amp=0.015)
    # Back cozy patches so rear view looks adorable too
    s_back1 = _spot_mask(dx, dy, dz, (0.32, 0.90, 0.25), radius=0.48, softness=0.045, scale_xyz=(1.1, 1.0, 0.95), noise=b_noise, noise_amp=0.025)
    s_back2 = _spot_mask(dx, dy, dz, (-0.52, 0.80, -0.32), radius=0.38, softness=0.045, scale_xyz=(1.05, 1.0, 0.95), noise=b_noise, noise_amp=0.025)

    b_mask = np.clip(np.maximum.reduce([s_right, s_left, s_front, s_back1, s_back2]), 0.0, 1.0)
    b_ring = np.clip(b_mask * (1.0 - b_mask) * 4.0, 0.0, 1.0) * 0.22
    body = body * (1.0 - b_mask[..., None]) + bo_col * b_mask[..., None]
    body = _blend(body, orange_deep, b_ring)
    _save_rgb(body, "buchi_body_albedo.png")

    # Buchi Eye: Glossy dark espresso-black vertical oval anime eyes with warm amber lower shine & sparkling catchlights!
    ew, eh = 1024, 1024
    img = Image.new("RGBA", (ew, eh), (27, 22, 30, 255))
    glow = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    # Subtle warm dark-brown iris richness at lower half
    gdraw.ellipse([160, 460, 864, 925], fill=(92, 54, 42, 165))
    gdraw.ellipse([240, 560, 784, 895], fill=(150, 92, 62, 130))
    gdraw.ellipse([300, 650, 724, 865], fill=(210, 145, 98, 95))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=18))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)
    # Crisp dark center pupil accent
    draw.ellipse([315, 290, 709, 680], fill=(19, 15, 22, 255))
    # Big primary sparkling white anime catchlight
    draw.ellipse([235, 165, 505, 430], fill=(255, 255, 255, 255))
    # Secondary lower-right sparkle
    draw.ellipse([595, 620, 750, 770], fill=(255, 252, 245, 240))
    # Tiny twinkle dot
    draw.ellipse([605, 220, 675, 290], fill=(255, 255, 255, 220))
    out = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    _save_rgb(out, "buchi_eye.png")


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    generate_fur_bump()
    generate_paw_pad()
    generate_mouth_open()
    generate_kuro_textures()
    generate_buchi_textures()
    print("All textures generated successfully!")


if __name__ == "__main__":
    main()
