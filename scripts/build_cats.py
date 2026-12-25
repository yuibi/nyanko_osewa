"""Build two anime-style, rigged & animated 3D cat models faithful to images/8054.jpg.

Outputs:
  - assets/blender/kuro_cat.blend
  - assets/blender/buchi_cat.blend
  - assets/blender/both_cats_showcase.blend
  - public/models/kuro_cat.glb
  - public/models/buchi_cat.glb

Run with:
  .venv/bin/python scripts/build_cats.py
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(ROOT_DIR, "assets", "textures")
BLEND_DIR = os.path.join(ROOT_DIR, "assets", "blender")
GLB_DIR = os.path.join(ROOT_DIR, "public", "models")


# ---------------------------------------------------------------------------
# Helpers (Blender 5.x safe)
# ---------------------------------------------------------------------------

def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_bsdf_input(bsdf: bpy.types.Node, names: tuple[str, ...], value) -> bool:
    for n in names:
        sock = bsdf.inputs.get(n)
        if sock is not None:
            sock.default_value = value
            return True
    return False


def hex_rgba(h: str, a: float = 1.0) -> tuple[float, float, float, float]:
    """Convert sRGB hex color to linear RGBA for Blender shader sockets."""
    h = h.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i:i+2], 16) / 255.0
        # sRGB -> linear
        lin = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        vals.append(lin)
    return (vals[0], vals[1], vals[2], a)


def load_image(filename: str, non_color: bool = False) -> bpy.types.Image:
    path = os.path.join(TEX_DIR, filename)
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    else:
        img.colorspace_settings.name = "sRGB"
    img.pack()
    return img


def make_textured_material(
    name: str,
    albedo_file: str | None = None,
    base_hex: str = "#FFFFFF",
    roughness: float = 0.86,
    metallic: float = 0.0,
    specular: float = 0.35,
    bump_file: str | None = None,
    bump_strength: float = 0.06,
    sheen: float = 0.0,
    coat: float = 0.0,
    emission_strength: float = 0.0,
    emission_hex: str | None = None,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    set_bsdf_input(bsdf, ("Roughness",), roughness)
    set_bsdf_input(bsdf, ("Metallic",), metallic)
    set_bsdf_input(bsdf, ("Specular IOR Level", "Specular"), specular)
    if sheen > 0.0:
        set_bsdf_input(bsdf, ("Sheen Weight", "Sheen"), sheen)
    if coat > 0.0:
        set_bsdf_input(bsdf, ("Coat Weight", "Clearcoat"), coat)
        set_bsdf_input(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.08)

    if albedo_file is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-260, 120)
        tex.image = load_image(albedo_file, non_color=False)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission_strength > 0.0:
            em_sock = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
            if em_sock:
                nt.links.new(tex.outputs["Color"], em_sock)
            set_bsdf_input(bsdf, ("Emission Strength",), emission_strength)
    else:
        set_bsdf_input(bsdf, ("Base Color",), hex_rgba(base_hex))
        if emission_strength > 0.0:
            em_c = hex_rgba(emission_hex or base_hex)
            set_bsdf_input(bsdf, ("Emission Color", "Emission"), em_c)
            set_bsdf_input(bsdf, ("Emission Strength",), emission_strength)

    if bump_file is not None and bump_strength > 0.0:
        btex = nt.nodes.new("ShaderNodeTexImage")
        btex.location = (-420, -220)
        btex.image = load_image(bump_file, non_color=True)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.location = (-120, -220)
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(btex.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def set_smooth(obj: bpy.types.Object) -> None:
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True


def apply_subsurf(obj: bpy.types.Object, levels: int = 2) -> None:
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    set_smooth(obj)


def assign_spherical_uv(obj: bpy.types.Object, center: Vector, scale_xyz: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> None:
    """Front-centered equirectangular spherical UV matching scripts/generate_textures.py."""
    mesh = obj.data
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    sx, sy, sz = scale_xyz

    for poly in mesh.polygons:
        us = []
        vs = []
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            co = mesh.vertices[vi].co
            dx = (co.x - center.x) / sx
            dy = (co.y - center.y) / sy
            dz = (co.z - center.z) / sz
            length = math.sqrt(dx*dx + dy*dy + dz*dz)
            if length < 1e-8:
                u, v = 0.5, 0.5
            else:
                dx /= length
                dy /= length
                dz /= length
                az = math.atan2(dx, -dy)  # 0 at front (-Y), +pi/2 at +X, -pi/2 at -X
                el = math.asin(max(-1.0, min(1.0, dz)))
                u = 0.5 + az / (2.0 * math.pi)
                v = 0.5 + el / math.pi
            us.append(u)
            vs.append(v)

        # Handle wrap-around at back seam (u=0 / u=1)
        if max(us) - min(us) > 0.5:
            us = [u + 1.0 if u < 0.5 else u for u in us]

        for li, u, v in zip(poly.loop_indices, us, vs):
            uv_layer.data[li].uv = (u, v)


def assign_leg_vertical_uv(
    obj: bpy.types.Object,
    z_min: float,
    z_max: float,
    center_xy: tuple[float, float],
    y_bias: float = 0.0,
    y_ref: float = 0.0,
) -> None:
    """Cylindrical vertical UV mapping for white-sock paws (v=0 sole -> v=1 upper leg)."""
    mesh = obj.data
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    cx, cy = center_xy
    span = max(1e-6, z_max - z_min)

    for poly in mesh.polygons:
        us = []
        vs = []
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            co = mesh.vertices[vi].co
            u = 0.5 + math.atan2(co.x - cx, -(co.y - cy)) / (2.0 * math.pi)
            z_eff = co.z + y_bias * max(0.0, co.y - y_ref)
            v = _clamp01((z_eff - z_min) / span)
            us.append(u)
            vs.append(v)

        if max(us) - min(us) > 0.5:
            us = [u + 1.0 if u < 0.5 else u for u in us]

        for li, u, v in zip(poly.loop_indices, us, vs):
            uv_layer.data[li].uv = (u, v)


def recalc_obj_normals(obj: bpy.types.Object) -> None:
    """Ensure every closed mesh has outward-facing normals (positive signed volume)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def new_mesh_obj(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material | None = None, collection=None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    set_smooth(obj)
    return obj


# ---------------------------------------------------------------------------
# Head surface math (for exact conforming eyes, eyelids, blushes, mouth)
# ---------------------------------------------------------------------------

def head_surface_point(rx: float, ry: float, rz: float, center: Vector, x_frac: float, z_frac: float, offset: float = 0.0) -> tuple[Vector, Vector]:
    """Return point on front (-Y) side of plump chibi head ellipsoid + outward normal."""
    r2 = x_frac * x_frac + z_frac * z_frac
    y_frac = -math.sqrt(max(0.02, 1.0 - min(0.98, r2)))
    # Subtle plump-cheek widening below center (matches cute chibi cheeks in 8054.jpg)
    cheek_puff = 1.0 + 0.09 * math.exp(-((z_frac + 0.22) / 0.42) ** 2)
    local = Vector((x_frac * rx * cheek_puff, y_frac * ry, z_frac * rz))
    # Gentle snout fullness near lower front center
    snout = math.exp(-(x_frac / 0.36) ** 2 - ((z_frac + 0.24) / 0.30) ** 2)
    local.y -= snout * (ry * 0.065)
    # Normal estimate from ellipsoid gradient
    n = Vector((x_frac / max(rx, 1e-4), y_frac / max(ry, 1e-4), z_frac / max(rz, 1e-4))).normalized()
    return center + local + n * offset, n


# ---------------------------------------------------------------------------
# Geometry Builders
# ---------------------------------------------------------------------------

def build_head(cfg: dict, mat_head: bpy.types.Material, col) -> tuple[bpy.types.Object, Vector, tuple[float, float, float]]:
    s = cfg["scale"]
    rx = cfg["head_rx"] * s
    ry = cfg["head_ry"] * s
    rz = cfg["head_rz"] * s
    center = Vector((0.0, -0.008 * s, cfg["head_z"] * s))

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=22, radius=1.0)
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Plump lower cheeks (adorable soft mochi width!)
        cheek_puff = 1.0 + 0.09 * math.exp(-((nz + 0.22) / 0.42) ** 2)
        # Gentle flattening at bottom chin & top crown (keeps wide cute chibi oval from 8054.jpg)
        top_flat = 1.0 - 0.06 * max(0.0, nz) ** 2
        bot_flat = 1.0 - 0.09 * max(0.0, -nz) ** 2
        x = nx * rx * cheek_puff
        y = ny * ry
        z = nz * rz * top_flat * bot_flat
        # Subtle snout puff on front center
        if ny < 0:
            front_w = (-ny) ** 1.5
            snout = front_w * math.exp(-(nx / 0.36) ** 2 - ((nz + 0.24) / 0.30) ** 2)
            y -= snout * (ry * 0.065)
        v.co = center + Vector((x, y, z))

    obj = new_mesh_obj(f"{cfg['id']}_head", bm, mat_head, col)
    apply_subsurf(obj, levels=1)
    assign_spherical_uv(obj, center, scale_xyz=(rx, ry, rz))
    return obj, center, (rx, ry, rz)


def build_ear(
    cfg: dict,
    side: int,  # -1 = viewer left (cat right), +1 = viewer right (cat left)
    head_center: Vector,
    head_r: tuple[float, float, float],
    mat_outer: bpy.types.Material,
    mat_inner: bpy.types.Material,
    col,
) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Build large rounded-triangular chibi cat ear with concave pink inner triangle."""
    s = cfg["scale"]
    rx, ry, rz = head_r
    label = "L" if side > 0 else "R"

    # Ear dimensions (generous kawaii rounded triangle faithful to 8054.jpg)
    w_base = cfg["ear_w"] * s
    h_ear = cfg["ear_h"] * s
    thick = cfg["ear_thick"] * s

    # Outer ear shell built as stacked rings tapering to a cute rounded tip
    bm = bmesh.new()
    n_rings = 7
    n_seg = 16
    rings = []
    for ri in range(n_rings + 1):
        t = ri / n_rings  # 0 base -> 1 tip
        # Cute rounded triangle width profile
        width = w_base * ((1.0 - t) ** 0.72) * (1.0 + 0.14 * math.sin(t * math.pi))
        depth = thick * ((1.0 - t) ** 0.68) * (1.0 + 0.1 * math.sin(t * math.pi))
        if ri == n_rings:
            width = 0.008 * s
            depth = 0.006 * s
        zc = t * h_ear
        # Slight outward lean & forward cup
        xc = side * (t * 0.012 * s)
        yc = -0.006 * s * math.sin(t * math.pi)
        ring = []
        for si in range(n_seg):
            ang = (si / n_seg) * 2.0 * math.pi
            cx = math.cos(ang)
            cy = math.sin(ang)
            # Slightly flatten front (-Y) face so pink inner pad recesses cleanly
            y_scale = 0.62 if cy < 0 else 1.15
            px = xc + cx * width
            py = yc + cy * depth * y_scale
            # Gentle concave scoop on front face
            if cy < -0.25 and 0.1 < t < 0.85:
                py += (-cy - 0.25) * depth * 0.38 * math.sin(t * math.pi)
            ring.append(bm.verts.new((px, py, zc)))
        rings.append(ring)

    for ri in range(n_rings):
        r0, r1 = rings[ri], rings[ri + 1]
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    # Place ear snugly lower onto upper crown of head so NO floating bottom corner shows!
    ear_base_pos = head_center + Vector((side * cfg["ear_x"] * s, 0.008 * s, rz * 0.56))
    ear_rot = Euler((math.radians(-4.0), math.radians(side * cfg["ear_tilt_deg"]), math.radians(side * 8.0)), "XYZ")
    mat_xf = Matrix.Translation(ear_base_pos) @ ear_rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat_xf, verts=bm.verts)

    outer_obj = new_mesh_obj(f"{cfg['id']}_ear_{label}", bm, mat_outer, col)
    apply_subsurf(outer_obj, levels=1)
    assign_spherical_uv(outer_obj, head_center, scale_xyz=(rx, ry, rz))

    # Inner pink triangular ear pad (matching bright pink triangles in 8054.jpg!)
    bm_in = bmesh.new()
    in_rings = []
    for ri in range(5):
        t = 0.14 + (ri / 4.0) * 0.68
        width = w_base * 0.56 * ((1.0 - t) ** 0.78)
        depth = thick * 0.28 * ((1.0 - t) ** 0.72)
        if ri == 4:
            width = 0.005 * s
            depth = 0.004 * s
        zc = t * h_ear
        xc = side * (t * 0.012 * s)
        # Push slightly forward into the concave front scoop
        yc = -thick * 0.34 * ((1.0 - t) ** 0.55) - 0.005 * s
        ring = []
        for si in range(12):
            ang = (si / 12.0) * 2.0 * math.pi
            px = xc + math.cos(ang) * width
            py = yc + math.sin(ang) * depth
            ring.append(bm_in.verts.new((px, py, zc)))
        in_rings.append(ring)
    for ri in range(4):
        r0, r1 = in_rings[ri], in_rings[ri + 1]
        for si in range(12):
            sn = (si + 1) % 12
            bm_in.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
    bm_in.faces.new(in_rings[0][::-1])
    bm_in.faces.new(in_rings[-1])
    bmesh.ops.transform(bm_in, matrix=mat_xf, verts=bm_in.verts)
    inner_obj = new_mesh_obj(f"{cfg['id']}_ear_inner_{label}", bm_in, mat_inner, col)
    apply_subsurf(inner_obj, levels=1)

    return outer_obj, inner_obj


def build_curved_eye_patch(
    name: str,
    head_center: Vector,
    head_r: tuple[float, float, float],
    x_center_frac: float,
    z_center_frac: float,
    rx_frac: float,
    rz_frac: float,
    offset: float,
    mat: bpy.types.Material,
    col,
) -> bpy.types.Object:
    """Build a smoothly curved oval lens conforming closely to the chibi face surface."""
    rx, ry, rz = head_r
    bm = bmesh.new()
    n_u, n_v = 16, 16
    verts_grid = []
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Oval grid mapped smoothly via elliptical disk coordinates
    for iv in range(n_v + 1):
        tv = iv / n_v  # 0 bottom -> 1 top
        row = []
        v_norm = (tv - 0.5) * 2.0  # [-1, 1]
        for iu in range(n_u + 1):
            tu = iu / n_u  # 0 left -> 1 right
            u_norm = (tu - 0.5) * 2.0  # [-1, 1]
            # Smooth square-to-circle (squircle-free radial mapping)
            cx = u_norm * math.sqrt(max(0.0, 1.0 - 0.5 * v_norm * v_norm))
            cz = v_norm * math.sqrt(max(0.0, 1.0 - 0.5 * u_norm * u_norm))
            xf = x_center_frac + cx * rx_frac
            zf = z_center_frac + cz * rz_frac
            # Tiny extra dome bulge in the center of the glossy eye
            dome = (1.0 - min(1.0, cx*cx + cz*cz)) * 0.0045
            pos, _ = head_surface_point(rx, ry, rz, head_center, xf, zf, offset=offset + dome)
            row.append((bm.verts.new(pos), 0.5 + cx * 0.49, 0.5 + cz * 0.49))
        verts_grid.append(row)

    for iv in range(n_v):
        for iu in range(n_u):
            v00, u00, w00 = verts_grid[iv][iu]
            v10, u10, w10 = verts_grid[iv][iu + 1]
            v11, u11, w11 = verts_grid[iv + 1][iu + 1]
            v01, u01, w01 = verts_grid[iv + 1][iu]
            face = bm.faces.new((v00, v10, v11, v01))
            for loop, (uu, ww) in zip(face.loops, [(u00, w00), (u10, w10), (u11, w11), (u01, w01)]):
                loop[uv_layer].uv = (uu, ww)

    return new_mesh_obj(name, bm, mat, col)


def build_expression_arc(
    name: str,
    head_center: Vector,
    head_r: tuple[float, float, float],
    pts_frac: list[tuple[float, float]],
    thickness: float,
    offset: float,
    mat: bpy.types.Material,
    col,
) -> bpy.types.Object:
    """Build a smooth rounded 3D stroke ribbon lying snugly along the face contour."""
    rx, ry, rz = head_r
    bm = bmesh.new()
    n_seg = 10
    rings = []
    n_pts = len(pts_frac)
    for i, (xf, zf) in enumerate(pts_frac):
        t = i / max(1, n_pts - 1)
        # Slightly taper ends cleanly
        rad = thickness * (0.45 + 0.55 * math.sin(t * math.pi))
        pos, norm = head_surface_point(rx, ry, rz, head_center, xf, zf, offset=offset)
        if i == 0:
            p2, _ = head_surface_point(rx, ry, rz, head_center, pts_frac[1][0], pts_frac[1][1], offset=offset)
            tang = (p2 - pos).normalized()
        elif i == n_pts - 1:
            p0, _ = head_surface_point(rx, ry, rz, head_center, pts_frac[-2][0], pts_frac[-2][1], offset=offset)
            tang = (pos - p0).normalized()
        else:
            p0, _ = head_surface_point(rx, ry, rz, head_center, pts_frac[i-1][0], pts_frac[i-1][1], offset=offset)
            p2, _ = head_surface_point(rx, ry, rz, head_center, pts_frac[i+1][0], pts_frac[i+1][1], offset=offset)
            tang = (p2 - p0).normalized()
        binorm = tang.cross(norm).normalized()
        ring = []
        for si in range(n_seg):
            ang = (si / n_seg) * 2.0 * math.pi
            d = (binorm * math.cos(ang) + norm * math.sin(ang) * 0.65) * rad
            ring.append(bm.verts.new(pos + d))
        rings.append(ring)

    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return new_mesh_obj(name, bm, mat, col)


def add_hide_shape_key(obj: bpy.types.Object, key_name: str, head_center: Vector, hide_by_default: bool = True) -> None:
    """Create a Basis (reusing existing if present) + morph shape key that tucks/reveals an expression mesh."""
    mesh = obj.data
    if len(mesh.vertices) == 0:
        return
    has_sk = mesh.shape_keys is not None and "Basis" in mesh.shape_keys.key_blocks
    basis = mesh.shape_keys.key_blocks["Basis"] if has_sk else obj.shape_key_add(name="Basis")
    target = obj.shape_key_add(name=key_name)

    # Use Basis coordinates as reference for visible/tucked direction
    c = sum((v.co for v in mesh.vertices), Vector((0, 0, 0))) / len(mesh.vertices)
    tuck_vec = head_center - c
    tuck_dir = tuck_vec.normalized() if tuck_vec.length > 1e-5 else Vector((0, 1, 0))
    tuck_dist = 0.032

    if hide_by_default:
        for i, v in enumerate(mesh.vertices):
            vis = v.co.copy()
            tucked = c + (vis - c) * 0.15 + tuck_dir * tuck_dist
            if not has_sk:
                basis.data[i].co = tucked
            target.data[i].co = vis
    else:
        for i, v in enumerate(mesh.vertices):
            vis = v.co.copy()
            tucked = c + (vis - c) * 0.15 + tuck_dir * tuck_dist
            if not has_sk:
                basis.data[i].co = vis
            target.data[i].co = tucked
    target.value = 0.0


def build_mouth_and_nose(
    cfg: dict,
    head_center: Vector,
    head_r: tuple[float, float, float],
    mat_line: bpy.types.Material,
    mat_pink: bpy.types.Material,
    mat_tongue: bpy.types.Material,
    col,
) -> dict[str, bpy.types.Object]:
    s = cfg["scale"]
    rx, ry, rz = head_r
    objs: dict[str, bpy.types.Object] = {}

    if cfg["id"] == "kuro":
        # Tiny adorable ^ / n kitten nose-mouth right between lower inner edges of huge eyes (faithful to 8054.jpg!)
        pts = []
        for i in range(13):
            t = i / 12.0
            xf = (t - 0.5) * 0.13
            zf = -0.31 + 0.058 * math.sin(t * math.pi)
            pts.append((xf, zf))
        m_closed = build_expression_arc(f"{cfg['id']}_mouth_closed", head_center, head_r, pts, 0.0052 * s, 0.0040 * s, mat_line, col)
        add_hide_shape_key(m_closed, "meow", head_center, hide_by_default=False)
        add_hide_shape_key(m_closed, "sad", head_center, hide_by_default=False)
        objs["mouth_closed"] = m_closed
    else:
        # Classic cute ω ("w") cat mouth for Buchi (faithful to 8054.jpg!)
        pts_l = []
        pts_r = []
        for i in range(11):
            t = i / 10.0
            xfl = -0.175 + t * 0.175
            zfl = -0.30 - 0.085 * math.sin(t * math.pi)
            pts_l.append((xfl, zfl))
            xfr = t * 0.175
            zfr = -0.30 - 0.085 * math.sin(t * math.pi)
            pts_r.append((xfr, zfr))
        # Merge into single continuous ω path (NO pink nose for ミケちゃん per user request!)
        pts_w = pts_l + pts_r[1:]
        m_closed = build_expression_arc(f"{cfg['id']}_mouth_closed", head_center, head_r, pts_w, 0.0052 * s, 0.0042 * s, mat_line, col)
        add_hide_shape_key(m_closed, "meow", head_center, hide_by_default=False)
        add_hide_shape_key(m_closed, "sad", head_center, hide_by_default=False)
        objs["mouth_closed"] = m_closed

    # Cute downturned sad mouth (︵) shown when any stat is low
    pts_sad = []
    sad_w = 0.19 if cfg["id"] == "kuro" else 0.21
    sad_z = -0.39 if cfg["id"] == "kuro" else -0.40
    for i in range(13):
        t = i / 12.0
        xf = (t - 0.5) * sad_w
        zf = sad_z + 0.085 * math.sin(t * math.pi)
        pts_sad.append((xf, zf))
    m_sad = build_expression_arc(f"{cfg['id']}_mouth_sad", head_center, head_r, pts_sad, 0.0062 * s, 0.0046 * s, mat_line, col)
    add_hide_shape_key(m_sad, "sad", head_center, hide_by_default=True)
    objs["mouth_sad"] = m_sad

    # Open cute pink "meow" mouth (D-shaped happy open cat mouth)
    mz = -0.36 if cfg["id"] == "kuro" else -0.38
    mrx = 0.14 if cfg["id"] == "kuro" else 0.17
    mrz = 0.14 if cfg["id"] == "kuro" else 0.17
    m_open = build_curved_eye_patch(
        f"{cfg['id']}_mouth_open",
        head_center, head_r,
        x_center_frac=0.0, z_center_frac=mz,
        rx_frac=mrx, rz_frac=mrz,
        offset=0.0045 * s,
        mat=mat_tongue,
        col=col,
    )
    add_hide_shape_key(m_open, "meow", head_center, hide_by_default=True)
    objs["mouth_open"] = m_open

    return objs


def build_whiskers(
    cfg: dict,
    head_center: Vector,
    head_r: tuple[float, float, float],
    mat_whisker: bpy.types.Material,
    col,
) -> list[bpy.types.Object]:
    s = cfg["scale"]
    rx, ry, rz = head_r
    out = []
    for side in (-1, 1):
        label = "L" if side > 0 else "R"
        for wi, (z_off, tilt, length) in enumerate([(-0.09, 0.022, 0.036), (-0.21, -0.016, 0.034)]):
            bm = bmesh.new()
            start, norm = head_surface_point(rx, ry, rz, head_center, side * 0.78, z_off, offset=-0.005 * s)
            n_pts = 7
            n_seg = 6
            rings = []
            for i in range(n_pts):
                t = i / (n_pts - 1)
                p = start + Vector((
                    side * length * s * t,
                    -0.010 * s * t + 0.012 * s * (t ** 2),
                    tilt * s * t - 0.012 * s * (t ** 2),
                ))
                rad = (0.0038 * (1.0 - t * 0.62)) * s
                ring = []
                for si in range(n_seg):
                    ang = (si / n_seg) * 2.0 * math.pi
                    ring.append(bm.verts.new(p + Vector((0.0, math.cos(ang) * rad, math.sin(ang) * rad))))
                rings.append(ring)
            for i in range(n_pts - 1):
                for si in range(n_seg):
                    sn = (si + 1) % n_seg
                    bm.faces.new((rings[i][si], rings[i][sn], rings[i+1][sn], rings[i+1][si]))
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
            out.append(new_mesh_obj(f"{cfg['id']}_whisker_{label}_{wi}", bm, mat_whisker, col))
    return out


def build_body(cfg: dict, mat_body: bpy.types.Material, col) -> bpy.types.Object:
    """Build plump cuddly sitting chibi pear torso resting cleanly on Z=0."""
    s = cfg["scale"]
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=22, radius=1.0)
    center = Vector((0.0, 0.015 * s, 0.125 * s))
    rx = cfg["body_rx"] * s
    ry = cfg["body_ry"] * s
    rz = cfg["body_rz"] * s

    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Pear shape: wider cozy hips/belly at bottom, gently narrower shoulders at top
        pear = 1.0 + 0.24 * (1.0 - _clamp01((nz + 0.6) / 1.4))
        # Cute plump sitting bottom resting smoothly flat near Z = 0
        z = center.z + nz * rz
        if z < 0.012 * s:
            z = max(0.0, z * 0.35 + 0.004 * s)
        # Round belly slightly forward & plump rump back
        y = center.y + ny * ry * pear
        if ny > 0 and nz < 0.2:
            y += 0.022 * s * (ny ** 1.4) * (1.0 - max(0.0, nz))
        x = center.x + nx * rx * pear
        v.co = Vector((x, y, z))

    obj = new_mesh_obj(f"{cfg['id']}_body", bm, mat_body, col)
    apply_subsurf(obj, levels=1)
    assign_spherical_uv(obj, center, scale_xyz=(rx, ry, rz))
    return obj


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def build_paw_pads(
    name_prefix: str,
    paw_center: Vector,
    paw_rx: float,
    paw_ry: float,
    paw_rz: float,
    mat_pad: bpy.types.Material,
    col,
) -> list[bpy.types.Object]:
    """Build 5 individually sculpted 3D mochi-pink paw pads, recessed inside furry rim so hidden when sitting."""
    pads = []
    # Inset radially (0.78x) and seat flush/slightly recessed inside flat paw bottom (paw_rz * 0.72)
    # so ZERO pink peeks out when sitting flat on the floor/rug, yet pops vividly when paw is raised!
    inset = 0.80
    pad_z = paw_center.z - paw_rz * 0.77
    bm_m = bmesh.new()
    bmesh.ops.create_uvsphere(bm_m, u_segments=14, v_segments=10, radius=1.0)
    main_pos = Vector((paw_center.x, paw_center.y + paw_ry * 0.12 * inset, pad_z))
    for v in bm_m.verts:
        hx = v.co.x * paw_rx * 0.41 * inset * (1.0 + 0.14 * max(0.0, v.co.y))
        hy = v.co.y * paw_ry * 0.35 * inset
        hz = v.co.z * paw_rz * 0.14
        v.co = main_pos + Vector((hx, hy, hz))
    pads.append(new_mesh_obj(f"{name_prefix}_pad_main", bm_m, mat_pad, col))

    bean_layout = [
        (-0.46, -0.31, 0.165, 0.195, 0.28),
        (-0.17, -0.49, 0.175, 0.21, 0.10),
        (0.17, -0.49, 0.175, 0.21, -0.10),
        (0.46, -0.31, 0.165, 0.195, -0.28),
    ]
    for bi, (bx, by, brx, bry, ang) in enumerate(bean_layout):
        bm_b = bmesh.new()
        bmesh.ops.create_uvsphere(bm_b, u_segments=12, v_segments=9, radius=1.0)
        b_pos = Vector((paw_center.x + bx * paw_rx * inset, paw_center.y + by * paw_ry * inset, pad_z))
        ca, sa = math.cos(ang), math.sin(ang)
        for v in bm_b.verts:
            lx = v.co.x * paw_rx * brx * inset
            ly = v.co.y * paw_ry * bry * inset
            lz = v.co.z * paw_rz * 0.13
            v.co = b_pos + Vector((lx * ca - ly * sa, lx * sa + ly * ca, lz))
        pads.append(new_mesh_obj(f"{name_prefix}_pad_toe{bi}", bm_b, mat_pad, col))

    return pads


def build_front_leg(
    cfg: dict,
    side: int,  # +1 = viewer right (cat left, L), -1 = viewer left (cat right, R)
    mat_body: bpy.types.Material,
    mat_pad: bpy.types.Material,
    col,
) -> tuple[bpy.types.Object, list[bpy.types.Object], Vector, Vector]:
    """Build articulated plump front chibi leg + paw with 5 sculpted 3D pink paw pads."""
    s = cfg["scale"]
    label = "L" if side > 0 else "R"

    shoulder = Vector((side * 0.056 * s, -0.052 * s, 0.162 * s))
    paw_c = Vector((side * 0.048 * s, -0.092 * s, 0.030 * s))
    paw_rx = 0.040 * s
    paw_ry = 0.044 * s
    paw_rz = 0.029 * s

    bm = bmesh.new()
    n_rings = 10
    n_seg = 16
    rings = []
    for ri in range(n_rings + 1):
        t = ri / n_rings  # 0 shoulder -> 1 paw bottom
        c = shoulder.lerp(paw_c, t)
        if t < 0.72:
            u = t / 0.72
            rx = (0.038 + 0.004 * math.sin(u * math.pi)) * s
            ry = (0.038 + 0.004 * math.sin(u * math.pi)) * s
        else:
            # Smoothly puff into cute rounded kitten paw
            u = (t - 0.72) / 0.28
            puff = math.sin(u * math.pi * 0.55)
            rx = (0.036 * (1.0 - puff * 0.05) + paw_rx * 0.22 * puff)
            ry = (0.036 + paw_ry * 0.28 * puff)
            c.y -= 0.012 * s * puff
        ring = []
        for si in range(n_seg):
            ang = (si / n_seg) * 2.0 * math.pi
            px = c.x + math.cos(ang) * rx
            py = c.y + math.sin(ang) * ry
            pz = c.z
            if ri == n_rings:
                pz = max(0.001 * s, paw_c.z - paw_rz * 0.88)
            ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)

    for ri in range(n_rings):
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri+1][sn], rings[ri+1][si]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    # Add smooth rounded paw dome directly merged for plump silhouette
    bm_paw = bmesh.new()
    bmesh.ops.create_uvsphere(bm_paw, u_segments=18, v_segments=12, radius=1.0)
    for v in bm_paw.verts:
        px = v.co.x * paw_rx
        py = v.co.y * paw_ry
        pz = v.co.z * paw_rz
        if pz < -paw_rz * 0.65:
            pz = -paw_rz * 0.88
        v.co = paw_c + Vector((px, py, pz))

    # Join paw dome into leg mesh cleanly
    leg_obj = new_mesh_obj(f"{cfg['id']}_front_leg_{label}", bm, mat_body, col)
    paw_obj = new_mesh_obj(f"{cfg['id']}_front_paw_tmp_{label}", bm_paw, mat_body, col)
    bpy.ops.object.select_all(action="DESELECT")
    leg_obj.select_set(True)
    paw_obj.select_set(True)
    bpy.context.view_layer.objects.active = leg_obj
    bpy.ops.object.join()
    recalc_obj_normals(leg_obj)
    apply_subsurf(leg_obj, levels=1)
    recalc_obj_normals(leg_obj)
    if cfg["id"] == "kuro":
        assign_leg_vertical_uv(leg_obj, z_min=0.0, z_max=0.165 * s, center_xy=(paw_c.x, paw_c.y))
    else:
        assign_spherical_uv(leg_obj, Vector((0.0, 0.015 * s, 0.125 * s)), scale_xyz=(cfg["body_rx"] * s, cfg["body_ry"] * s, cfg["body_rz"] * s))

    pads = build_paw_pads(f"{cfg['id']}_front_{label}", paw_c, paw_rx, paw_ry, paw_rz, mat_pad, col)
    return leg_obj, pads, shoulder, paw_c


def build_back_leg(
    cfg: dict,
    side: int,
    mat_body: bpy.types.Material,
    mat_pad: bpy.types.Material,
    col,
) -> tuple[bpy.types.Object, list[bpy.types.Object], Vector, Vector]:
    """Build plump rounded sitting haunch + tucked hind paw with 5 sculpted 3D pink paw pads."""
    s = cfg["scale"]
    label = "L" if side > 0 else "R"

    hip = Vector((side * 0.095 * s, 0.025 * s, 0.072 * s))
    paw_c = Vector((side * 0.095 * s, -0.056 * s, 0.025 * s))

    # Plump sitting thigh/haunch
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=18, v_segments=14, radius=1.0)
    for v in bm_h.verts:
        px = v.co.x * 0.058 * s
        py = v.co.y * 0.074 * s
        pz = v.co.z * 0.068 * s
        z = hip.z + pz
        if z < 0.004 * s:
            z = 0.004 * s
        v.co = Vector((hip.x + px, hip.y + py, z))
    haunch_obj = new_mesh_obj(f"{cfg['id']}_back_leg_{label}", bm_h, mat_body, col)

    # Tucked hind paw
    paw_rx = 0.036 * s
    paw_ry = 0.044 * s
    paw_rz = 0.024 * s
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=16, v_segments=12, radius=1.0)
    for v in bm_p.verts:
        pz = v.co.z * paw_rz
        if pz < -paw_rz * 0.65:
            pz = -paw_rz * 0.88
        v.co = paw_c + Vector((v.co.x * paw_rx, v.co.y * paw_ry, pz))
    paw_obj = new_mesh_obj(f"{cfg['id']}_back_paw_tmp_{label}", bm_p, mat_body, col)

    bpy.ops.object.select_all(action="DESELECT")
    haunch_obj.select_set(True)
    paw_obj.select_set(True)
    bpy.context.view_layer.objects.active = haunch_obj
    bpy.ops.object.join()
    recalc_obj_normals(haunch_obj)
    apply_subsurf(haunch_obj, levels=1)
    recalc_obj_normals(haunch_obj)
    if cfg["id"] == "kuro":
        assign_leg_vertical_uv(haunch_obj, z_min=0.0, z_max=0.145 * s, center_xy=(paw_c.x, paw_c.y), y_bias=0.35, y_ref=-0.02 * s)
    else:
        assign_spherical_uv(haunch_obj, Vector((0.0, 0.015 * s, 0.125 * s)), scale_xyz=(cfg["body_rx"] * s, cfg["body_ry"] * s, cfg["body_rz"] * s))

    pads = build_paw_pads(f"{cfg['id']}_back_{label}", paw_c, paw_rx, paw_ry, paw_rz, mat_pad, col)
    return haunch_obj, pads, hip, paw_c


def build_collar_bell_tuft(
    cfg: dict,
    mat_collar: bpy.types.Material,
    mat_bell: bpy.types.Material,
    mat_slit: bpy.types.Material,
    mat_tuft: bpy.types.Material,
    col,
) -> dict[str, bpy.types.Object]:
    s = cfg["scale"]
    collar_z = cfg["collar_z"] * s
    collar_rx = cfg["collar_rx"] * s
    collar_ry = cfg["collar_ry"] * s
    band_r = cfg["collar_band_r"] * s

    # Sculpted curved collar band hugging the neck snugly
    bm_c = bmesh.new()
    n_u = 32
    n_v = 12
    rings = []
    for iu in range(n_u):
        ang = (iu / n_u) * 2.0 * math.pi
        cx = math.sin(ang) * collar_rx
        cy = -math.cos(ang) * collar_ry
        # Gently dip forward in front (-Y) like drawn in 8054.jpg
        cz = collar_z - 0.012 * s * math.cos(ang)
        out_dir = Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()
        up_dir = Vector((0.0, 0.0, 1.0))
        ring = []
        for iv in range(n_v):
            phi = (iv / n_v) * 2.0 * math.pi
            # Flattened ribbon cross-section (sleek & cozy)
            p = Vector((cx, cy, cz)) + out_dir * (math.cos(phi) * band_r * 0.72) + up_dir * (math.sin(phi) * band_r * 1.45)
            ring.append(bm_c.verts.new(p))
        rings.append(ring)
    for iu in range(n_u):
        iun = (iu + 1) % n_u
        for iv in range(n_v):
            ivn = (iv + 1) % n_v
            bm_c.faces.new((rings[iu][iv], rings[iun][iv], rings[iun][ivn], rings[iu][ivn]))
    collar_obj = new_mesh_obj(f"{cfg['id']}_collar", bm_c, mat_collar, col)
    apply_subsurf(collar_obj, levels=1)

    # Gold metallic Suzu Bell hanging at front (-Y)
    bell_r = cfg["bell_r"] * s
    bell_c = Vector((0.0, -collar_ry - band_r * 0.85, collar_z - 0.025 * s))

    bm_b = bmesh.new()
    bmesh.ops.create_uvsphere(bm_b, u_segments=22, v_segments=16, radius=bell_r)
    for v in bm_b.verts:
        # Raised cute equatorial ridge on suzu bell
        ridge = 1.0 + 0.11 * math.exp(-(v.co.z / (bell_r * 0.15)) ** 2)
        v.co = bell_c + Vector((v.co.x * ridge, v.co.y * ridge, v.co.z))
    bell_obj = new_mesh_obj(f"{cfg['id']}_bell", bm_b, mat_bell, col)

    # Dark front keyhole slit on bell (-Y front)
    bm_s = bmesh.new()
    # Vertical slit strip
    bmesh.ops.create_cube(bm_s, size=1.0)
    for v in bm_s.verts:
        v.co = bell_c + Vector((v.co.x * bell_r * 0.18, -bell_r * 1.04 + v.co.y * bell_r * 0.16, -bell_r * 0.30 + v.co.z * bell_r * 0.56))
    slit_obj = new_mesh_obj(f"{cfg['id']}_bell_slit", bm_s, mat_slit, col)

    # Small round keyhole center
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=12, v_segments=10, radius=bell_r * 0.20)
    for v in bm_h.verts:
        v.co = bell_c + Vector((v.co.x, -bell_r * 1.02 + v.co.y * 0.45, -bell_r * 0.06 + v.co.z))
    hole_obj = new_mesh_obj(f"{cfg['id']}_bell_hole", bm_h, mat_slit, col)

    # Top bell ring
    bm_r = bmesh.new()
    n_ru, n_rv = 14, 8
    ring_c = bell_c + Vector((0.0, 0.0, bell_r * 0.96))
    r_rings = []
    for iu in range(n_ru):
        a = (iu / n_ru) * 2.0 * math.pi
        rc = Vector((math.cos(a) * bell_r * 0.32, 0.0, math.sin(a) * bell_r * 0.32))
        out = rc.normalized()
        rr = []
        for iv in range(n_rv):
            p = (iv / n_rv) * 2.0 * math.pi
            rr.append(bm_r.verts.new(ring_c + rc + out * (math.cos(p) * bell_r * 0.10) + Vector((0.0, math.sin(p) * bell_r * 0.10, 0.0))))
        r_rings.append(rr)
    for iu in range(n_ru):
        iun = (iu + 1) % n_ru
        for iv in range(n_rv):
            ivn = (iv + 1) % n_rv
            bm_r.faces.new((r_rings[iu][iv], r_rings[iun][iv], r_rings[iun][ivn], r_rings[iu][ivn]))
    bell_ring_obj = new_mesh_obj(f"{cfg['id']}_bell_ring", bm_r, mat_bell, col)

    # Join bell parts into one clean mesh (preserving materials!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (bell_obj, slit_obj, hole_obj, bell_ring_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = bell_obj
    bpy.ops.object.join()
    recalc_obj_normals(bell_obj)

    # Signature fluffy creamy-white horizontal oval chest tuft right below the bell (faithful to BOTH cats in 8054.jpg!)
    bm_t = bmesh.new()
    bmesh.ops.create_uvsphere(bm_t, u_segments=22, v_segments=14, radius=1.0)
    tuft_c = Vector((0.0, -collar_ry * 0.96, collar_z - bell_r * 1.95))
    tx = cfg["tuft_rx"] * s
    ty = cfg["tuft_ry"] * s
    tz = cfg["tuft_rz"] * s
    for v in bm_t.verts:
        # Subtle cute fluffy bottom scallops
        fluff = 1.0 + 0.06 * math.cos(math.atan2(v.co.x, v.co.z) * 5.0) * (1.0 - abs(v.co.y))
        v.co = tuft_c + Vector((v.co.x * tx * fluff, v.co.y * ty, v.co.z * tz * fluff))
    tuft_obj = new_mesh_obj(f"{cfg['id']}_chest_tuft", bm_t, mat_tuft, col)
    apply_subsurf(tuft_obj, levels=1)

    return {
        "collar": collar_obj,
        "bell": bell_obj,
        "tuft": tuft_obj,
        "bell_center": bell_c,
    }


def build_tail(cfg: dict, mat_tail: bpy.types.Material, col) -> tuple[bpy.types.Object, list[Vector]]:
    """Build smooth curved upward tail on viewer's right (+X) with exact cylindrical UV (v=0 base -> v=1 tip)."""
    s = cfg["scale"]
    raw_pts = [Vector((p[0] * s, p[1] * s, p[2] * s)) for p in cfg["tail_pts"]]
    base_r = cfg["tail_r"] * s

    # Sample smooth Catmull-Rom-like polyline
    def catmull(p0, p1, p2, p3, t):
        t2 = t * t
        t3 = t2 * t
        return 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )

    ext = [raw_pts[0]] + raw_pts + [raw_pts[-1]]
    n_samples = 22
    pts = []
    for i in range(n_samples + 1):
        u = (i / n_samples) * (len(raw_pts) - 1)
        idx = min(int(u), len(raw_pts) - 2)
        t = u - idx
        pts.append(catmull(ext[idx], ext[idx + 1], ext[idx + 2], ext[idx + 3], t))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_seg = 16
    rings = []
    for i, p in enumerate(pts):
        v_coord = i / n_samples
        # Gentle plump rounded tip tapering cleanly
        if v_coord < 0.85:
            rad = base_r * (1.0 - 0.12 * v_coord)
        else:
            t_tip = (v_coord - 0.85) / 0.15
            rad = base_r * 0.898 * math.sqrt(max(0.02, 1.0 - t_tip * t_tip))
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n_samples:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.85 else Vector((1.0, 0.0, 0.0))
        norm = tang.cross(ref).normalized()
        binorm = norm.cross(tang).normalized()
        ring = []
        for si in range(n_seg):
            ang = (si / n_seg) * 2.0 * math.pi
            d = (norm * math.cos(ang) + binorm * math.sin(ang)) * rad
            ring.append(bm.verts.new(p + d))
        rings.append((ring, v_coord))

    for i in range(n_samples):
        r0, v0 = rings[i]
        r1, v1 = rings[i + 1]
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            u0 = si / n_seg
            u1 = (si + 1) / n_seg
            face = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
            for loop, (uu, vv) in zip(face.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                loop[uv_layer].uv = (uu, vv)
    f0 = bm.faces.new(rings[0][0][::-1])
    for loop in f0.loops:
        loop[uv_layer].uv = (0.5, 0.0)
    f1 = bm.faces.new(rings[-1][0])
    for loop in f1.loops:
        loop[uv_layer].uv = (0.5, 1.0)

    tail_obj = new_mesh_obj(f"{cfg['id']}_tail", bm, mat_tail, col)
    # 5 evenly spaced bone chain joints
    bone_pts = [pts[int(i * n_samples / 4)] for i in range(5)]
    return tail_obj, bone_pts


# ---------------------------------------------------------------------------
# Armature & Analytic Smooth Skinning
# ---------------------------------------------------------------------------

def dist_to_segment(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    return (p - (a + ab * t)).length


def build_armature(
    cfg: dict,
    head_center: Vector,
    head_r: tuple[float, float, float],
    bell_center: Vector,
    front_l_info: tuple[Vector, Vector],
    front_r_info: tuple[Vector, Vector],
    back_l_info: tuple[Vector, Vector],
    back_r_info: tuple[Vector, Vector],
    tail_pts: list[Vector],
    col,
) -> bpy.types.Object:
    s = cfg["scale"]
    arm_data = bpy.data.armatures.new(f"{cfg['id']}_armature")
    arm_obj = bpy.data.objects.new(f"{cfg['id']}_rig", arm_data)
    col.objects.link(arm_obj)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name: str, head: Vector, tail: Vector, parent_name: str | None = None, connected: bool = False):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connected
        return b

    # Core spine
    add_bone("root", Vector((0, 0, 0)), Vector((0, 0, 0.05 * s)))
    add_bone("pelvis", Vector((0, 0.015 * s, 0.065 * s)), Vector((0, 0.010 * s, 0.125 * s)), "root")
    add_bone("spine", Vector((0, 0.010 * s, 0.125 * s)), Vector((0, 0.004 * s, 0.195 * s)), "pelvis", True)
    add_bone("chest", Vector((0, 0.004 * s, 0.195 * s)), Vector((0, -0.004 * s, cfg["collar_z"] * s)), "spine", True)
    add_bone("neck", Vector((0, -0.004 * s, cfg["collar_z"] * s)), Vector((0, -0.008 * s, (cfg["head_z"] - 0.055) * s)), "chest", True)
    add_bone("head", Vector((0, -0.008 * s, (cfg["head_z"] - 0.055) * s)), head_center + Vector((0, 0, head_r[2] * 0.65)), "neck", True)

    # Ears
    for side, label in [(1, "L"), (-1, "R")]:
        ebase = head_center + Vector((side * cfg["ear_x"] * s, 0.008 * s, head_r[2] * 0.56))
        etip = ebase + Vector((side * 0.025 * s, 0.0, cfg["ear_h"] * s * 0.85))
        add_bone(f"ear_{label}", ebase, etip, "head")

    # Bell
    add_bone("bell", bell_center + Vector((0, 0, 0.025 * s)), bell_center - Vector((0, 0, 0.025 * s)), "chest")

    # Front legs & paws
    for label, (sh, pw) in [("L", front_l_info), ("R", front_r_info)]:
        wrist = sh.lerp(pw, 0.72)
        add_bone(f"front_leg_{label}", sh, wrist, "chest")
        add_bone(f"front_paw_{label}", wrist, pw + Vector((0, -0.015 * s, -0.012 * s)), f"front_leg_{label}", True)

    # Back legs & paws
    for label, (hip, pw) in [("L", back_l_info), ("R", back_r_info)]:
        ankle = hip.lerp(pw, 0.70)
        add_bone(f"back_leg_{label}", hip, ankle, "pelvis")
        add_bone(f"back_paw_{label}", ankle, pw + Vector((0, -0.015 * s, -0.010 * s)), f"back_leg_{label}", True)

    # Tail chain (4 bones)
    prev = "pelvis"
    for ti in range(4):
        bname = f"tail_0{ti+1}"
        add_bone(bname, tail_pts[ti], tail_pts[ti + 1], prev, connected=(ti > 0))
        prev = bname

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def assign_rigid_weight(obj: bpy.types.Object, arm_obj: bpy.types.Object, bone_name: str) -> None:
    obj.parent = arm_obj
    obj.parent_type = "OBJECT"
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


def assign_smooth_weights(obj: bpy.types.Object, arm_obj: bpy.types.Object, bone_names: list[str], sharpness: float = 18.0) -> None:
    obj.parent = arm_obj
    obj.parent_type = "OBJECT"
    vgs = {bn: obj.vertex_groups.new(name=bn) for bn in bone_names}
    segs = {bn: (arm_obj.data.bones[bn].head_local.copy(), arm_obj.data.bones[bn].tail_local.copy()) for bn in bone_names}
    for vi, v in enumerate(obj.data.vertices):
        p = v.co
        raw = []
        for bn in bone_names:
            d = dist_to_segment(p, segs[bn][0], segs[bn][1])
            w = math.exp(-d * sharpness)
            raw.append((bn, w))
        raw.sort(key=lambda x: x[1], reverse=True)
        top = raw[:3]
        total = sum(w for _, w in top)
        if total < 1e-10:
            vgs[bone_names[0]].add([vi], 1.0, "REPLACE")
        else:
            for bn, w in top:
                wn = w / total
                if wn > 0.01:
                    vgs[bn].add([vi], wn, "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


# ---------------------------------------------------------------------------
# Animation Clips (Blender 5.x Action + NLA safe)
# ---------------------------------------------------------------------------

def _new_nla_action(arm_obj: bpy.types.Object, name: str, frame_start: int, frame_end: int) -> bpy.types.Action:
    if arm_obj.animation_data is None:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=f"{arm_obj.name}_{name}")
    arm_obj.animation_data.action = act
    # Clear pose
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
    return act


def _push_nla(arm_obj: bpy.types.Object, act: bpy.types.Action, track_name: str, start_frame: int = 1) -> None:
    track = arm_obj.animation_data.nla_tracks.new()
    track.name = track_name
    strip = track.strips.new(track_name, start_frame, act)
    strip.name = track_name
    arm_obj.animation_data.action = None


def _key_bone(arm_obj: bpy.types.Object, bname: str, frame: int, rot: tuple[float, float, float] | None = None, loc: tuple[float, float, float] | None = None) -> None:
    pb = arm_obj.pose.bones.get(bname)
    if pb is None:
        return
    if rot is not None:
        pb.rotation_euler = rot
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    if loc is not None:
        pb.location = loc
        pb.keyframe_insert(data_path="location", frame=frame)


def _new_shape_action(objs: list[bpy.types.Object], name: str, key_frames: dict[str, list[tuple[int, float]]]) -> None:
    """Animate morph shape keys on expression meshes and push to NLA track sharing clip name."""
    for obj in objs:
        if not obj.data.shape_keys:
            continue
        sk = obj.data.shape_keys
        if sk.animation_data is None:
            sk.animation_data_create()
        has_any = False
        act = bpy.data.actions.new(name=f"{obj.name}_{name}")
        sk.animation_data.action = act
        for kname, frames in key_frames.items():
            kb = sk.key_blocks.get(kname)
            if kb is None:
                continue
            has_any = True
            for fr, val in frames:
                kb.value = val
                kb.keyframe_insert(data_path="value", frame=fr)
        if has_any:
            track = sk.animation_data.nla_tracks.new()
            track.name = name
            strip = track.strips.new(name, 1, act)
            strip.name = name
        else:
            bpy.data.actions.remove(act)
        sk.animation_data.action = None


def _reset_pose(arm_obj: bpy.types.Object) -> None:
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)


def _key_all_rest(arm_obj: bpy.types.Object, frame: int) -> None:
    """Explicitly key every bone at its current pose so clips never leak transforms across transitions."""
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        pb.keyframe_insert(data_path="location", frame=frame)


def build_animations(arm_obj: bpy.types.Object, expr_objs: list[bpy.types.Object], cfg: dict) -> None:
    s = cfg["scale"]
    fps = 30
    bpy.context.scene.render.fps = fps

    # 1. idle_sit (90 frames = 3.0s loop)
    act = _new_nla_action(arm_obj, "idle_sit", 1, 90)
    for fr, breath, tail_sway, ear_t, head_p in [
        (1,  0.000, -0.10,  0.00,  0.00),
        (23, 0.010,  0.12,  0.04,  0.02),
        (45, 0.000,  0.16,  0.00,  0.00),
        (68, 0.010, -0.06, -0.03, -0.015),
        (90, 0.000, -0.10,  0.00,  0.00),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "spine", fr, rot=(breath * 2.0, 0, 0))
        _key_bone(arm_obj, "chest", fr, rot=(breath * 1.4, 0, 0))
        _key_bone(arm_obj, "head", fr, rot=(head_p * 1.4, 0, tail_sway * 0.16))
        _key_bone(arm_obj, "ear_L", fr, rot=(ear_t * 1.4, 0, 0))
        _key_bone(arm_obj, "ear_R", fr, rot=(-ear_t * 0.7, 0, 0))
        _key_bone(arm_obj, "bell", fr, rot=(0, tail_sway * 0.30, 0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0, 0, tail_sway * 1.3))
        _key_bone(arm_obj, "tail_02", fr, rot=(0, tail_sway * 0.55, tail_sway * 1.0))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, tail_sway * 0.80, tail_sway * 1.1))
        _key_bone(arm_obj, "tail_04", fr, rot=(0, tail_sway * 0.65, tail_sway * 0.8))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "idle_sit")
    _new_shape_action(expr_objs, "idle_sit", {
        "blink": [(1, 0.0), (50, 0.0), (53, 1.0), (56, 1.0), (59, 0.0), (90, 0.0)],
        "happy": [(1, 0.0), (90, 0.0)],
        "meow":  [(1, 0.0), (90, 0.0)],
        "sad":   [(1, 0.0), (90, 0.0)],
    })

    # 1b. idle_sad (90 frames = 3.0s loop: worried drooped brows, ︵ sad mouth, drooped ears when any stat is low!)
    act = _new_nla_action(arm_obj, "idle_sad", 1, 90)
    for fr, sigh, tail_sway in [
        (1,  0.00, -0.05),
        (30, 1.00,  0.04),
        (60, 0.35,  0.06),
        (90, 0.00, -0.05),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, loc=(0, 0, -0.006 * s * sigh))
        _key_bone(arm_obj, "spine", fr, rot=(0.06 + 0.03 * sigh, 0, 0))
        _key_bone(arm_obj, "chest", fr, rot=(0.04 + 0.02 * sigh, 0, 0))
        _key_bone(arm_obj, "head", fr, rot=(0.15 + 0.05 * sigh, 0.04 * math.sin(fr * 0.07), 0.04 * tail_sway))
        _key_bone(arm_obj, "ear_L", fr, rot=(-0.26, 0, 0.28))
        _key_bone(arm_obj, "ear_R", fr, rot=(-0.26, 0, -0.28))
        _key_bone(arm_obj, "tail_01", fr, rot=(-0.18, 0, tail_sway))
        _key_bone(arm_obj, "tail_02", fr, rot=(-0.12, 0, tail_sway * 0.8))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "idle_sad")
    _new_shape_action(expr_objs, "idle_sad", {
        "blink": [(1, 0.0), (54, 0.0), (57, 1.0), (60, 1.0), (63, 0.0), (90, 0.0)],
        "happy": [(1, 0.0), (90, 0.0)],
        "meow":  [(1, 0.0), (90, 0.0)],
        "sad":   [(1, 1.0), (90, 1.0)],
    })

    # 2. show_paw_meow (60 frames = 2.0s: raises viewer-LEFT front paw R beside cheek, ALL 5 PINK 肉球 facing straight at camera -Y, adorable head tilt & meow!)
    act = _new_nla_action(arm_obj, "show_paw_meow", 1, 60)
    for fr, lift, tilt, sway in [
        (1,  0.00,  0.00,  0.00),
        (12, 1.00,  1.00,  0.20),
        (28, 1.04,  1.05, -0.20),
        (44, 1.00,  1.00,  0.16),
        (60, 0.00,  0.00,  0.00),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, rot=(0, 0, 0), loc=(0, 0, 0.008 * s * lift))
        _key_bone(arm_obj, "spine", fr, rot=(-0.06 * lift, 0.06 * tilt, 0))
        _key_bone(arm_obj, "chest", fr, rot=(-0.05 * lift, 0.06 * tilt, 0))
        _key_bone(arm_obj, "head", fr, rot=(-0.08 * lift, 0.14 * tilt, 0.08 * tilt))
        _key_bone(arm_obj, "ear_L", fr, rot=(0.12 * lift, 0, -0.06 * lift))
        _key_bone(arm_obj, "ear_R", fr, rot=(0.12 * lift, 0,  0.06 * lift))
        _key_bone(arm_obj, "bell", fr, rot=(0.08 * lift, sway * 0.6, 0))
        # True 1x bone deformation: negative X + outward Z swings front_leg_R (-X, viewer left) beside cheek with 肉球 facing straight at camera (+Z glTF / -Y Blender)!
        _key_bone(arm_obj, "front_leg_R", fr, rot=(-2.08 * lift, 0.0, -0.55 * lift))
        _key_bone(arm_obj, "front_paw_R", fr, rot=(0.36 * lift, 0.0, 0.0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0, 0, sway * 1.1))
        _key_bone(arm_obj, "tail_02", fr, rot=(0, sway * 0.75, sway * 0.95))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, sway * 0.95, sway * 0.85))
        _key_bone(arm_obj, "tail_04", fr, rot=(0, sway * 0.75, sway * 0.65))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "show_paw_meow")
    _new_shape_action(expr_objs, "show_paw_meow", {
        "blink": [(1, 0.0), (60, 0.0)],
        "happy": [(1, 0.0), (60, 0.0)],
        "meow":  [(1, 0.0), (9, 0.0), (14, 1.0), (46, 1.0), (54, 0.0), (60, 0.0)],
        "sad":   [(1, 0.0), (60, 0.0)],
    })

    # 3. happy_pet (60 frames = 2.0s: ^ ^ joyful eyes, cozy head lean & fast tail wag)
    act = _new_nla_action(arm_obj, "happy_pet", 1, 60)
    for fr, lean, wag in [
        (1,  0.00, -0.26),
        (15, 0.12,  0.26),
        (30, 0.00, -0.26),
        (45, 0.12,  0.26),
        (60, 0.00, -0.26),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, loc=(0, 0, 0.006 * s * (1.0 if lean > 0 else 0.0)))
        _key_bone(arm_obj, "spine", fr, rot=(0.06 * lean, wag * 0.20, 0))
        _key_bone(arm_obj, "head", fr, rot=(0.14 * (0.4 + lean * 4), wag * 0.36, 0))
        _key_bone(arm_obj, "ear_L", fr, rot=(-0.15, 0, 0.12))
        _key_bone(arm_obj, "ear_R", fr, rot=(-0.15, 0, -0.12))
        _key_bone(arm_obj, "bell", fr, rot=(0, wag * 0.8, 0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0, 0, wag * 1.25))
        _key_bone(arm_obj, "tail_02", fr, rot=(0, wag * 0.9, wag * 1.2))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, wag * 1.1, wag * 1.2))
        _key_bone(arm_obj, "tail_04", fr, rot=(0, wag * 1.0, wag * 0.9))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "happy_pet")
    _new_shape_action(expr_objs, "happy_pet", {
        "blink": [(1, 0.0), (60, 0.0)],
        "happy": [(1, 1.0), (60, 1.0)],
        "meow":  [(1, 0.0), (60, 0.0)],
        "sad":   [(1, 0.0), (60, 0.0)],
    })

    # 4. sleep (120 frames = 4.0s: genuine FLAT belly-down loaf/nap on cushion, tail curving flat OUTSIDE body!)
    act = _new_nla_action(arm_obj, "sleep", 1, 120)
    for fr, b in [(1, 0.0), (60, 1.0), (120, 0.0)]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, rot=(1.38, 0.0, 0.0), loc=(0, 0.10 * s, 0.022 * s + 0.004 * s * b))
        _key_bone(arm_obj, "spine", fr, rot=(0.06 + 0.025 * b, 0, 0))
        _key_bone(arm_obj, "chest", fr, rot=(0.04 + 0.025 * b, 0, 0))
        _key_bone(arm_obj, "head", fr, rot=(-1.20 + 0.03 * b, 0.26, 0.12))
        _key_bone(arm_obj, "ear_L", fr, rot=(-0.18, 0, 0.14))
        _key_bone(arm_obj, "ear_R", fr, rot=(-0.18, 0, -0.14))
        # Front paws neatly tucked forward under chin/chest flat on cushion (ZERO backward protrusion, ZERO pad peek!)
        _key_bone(arm_obj, "front_leg_L", fr, rot=(-1.48, 0.0,  0.14), loc=( 0.0052 * s, -0.0819 * s, 0.0637 * s))
        _key_bone(arm_obj, "front_paw_L", fr, rot=(0.0, 0.0, 0.0))
        _key_bone(arm_obj, "front_leg_R", fr, rot=(-1.48, 0.0, -0.14), loc=(-0.0052 * s, -0.0819 * s, 0.0637 * s))
        _key_bone(arm_obj, "front_paw_R", fr, rot=(0.0, 0.0, 0.0))
        # Hind legs folded snugly forward underneath lower hips (smooth clean rump from behind, ZERO blobs/pads!)
        _key_bone(arm_obj, "back_leg_L", fr, rot=(-1.38, 0.0,  0.05), loc=(-0.0180 * s, 0.0178 * s, -0.0401 * s))
        _key_bone(arm_obj, "back_paw_L", fr, rot=(0.0, 0.0, 0.0))
        _key_bone(arm_obj, "back_leg_R", fr, rot=(-1.38, 0.0, -0.05), loc=( 0.0180 * s, 0.0178 * s, -0.0401 * s))
        _key_bone(arm_obj, "back_paw_R", fr, rot=(0.0, 0.0, 0.0))
        # Tail curls snugly forward along the side of the belly ABOVE the cushion (ZERO body/cushion clipping!)
        if cfg["id"] == "kuro":
            _key_bone(arm_obj, "tail_01", fr, rot=(-0.458, -0.124, -0.522))
            _key_bone(arm_obj, "tail_02", fr, rot=(0.248,   0.024, -0.191))
            _key_bone(arm_obj, "tail_03", fr, rot=(0.329,  -0.038,  0.226))
            _key_bone(arm_obj, "tail_04", fr, rot=(0.127,  -0.010,  0.155))
        else:
            _key_bone(arm_obj, "tail_01", fr, rot=(-0.422, -0.123, -0.558))
            _key_bone(arm_obj, "tail_02", fr, rot=(0.171,   0.023, -0.267))
            _key_bone(arm_obj, "tail_03", fr, rot=(0.308,  -0.038,  0.244))
            _key_bone(arm_obj, "tail_04", fr, rot=(0.053,  -0.008,  0.283))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "sleep")
    _new_shape_action(expr_objs, "sleep", {
        "blink": [(1, 1.0), (120, 1.0)],
        "happy": [(1, 0.0), (120, 0.0)],
        "meow":  [(1, 0.0), (120, 0.0)],
        "sad":   [(1, 0.0), (120, 0.0)],
    })

    # 5. walk (32 frames = ~1.07s natural clip-free chibi trot synced for gentle forward ground scroll!)
    act = _new_nla_action(arm_obj, "walk", 1, 32)
    for fr, ph in [(1, 0.0), (9, 1.0), (17, 0.0), (25, -1.0), (32, 0.0)]:
        _reset_pose(arm_obj)
        bob = abs(ph) * 0.016 * s
        l_lift = max(0.0, ph)   # 0 -> 1 when L leg swings forward & up
        r_lift = max(0.0, -ph)  # 0 -> 1 when R leg swings forward & up
        # Front legs swing smoothly between planted (-0.08) and lifted-forward (-0.68) with outward clearance
        fl_rx = -0.08 - 0.60 * l_lift
        fr_rx = -0.08 - 0.60 * r_lift
        fl_paw_rx = 0.05 + 0.22 * l_lift
        fr_paw_rx = 0.05 + 0.22 * r_lift
        # Back legs alternate in diagonal opposition with outward clearance
        bl_rx = 0.10 - 0.38 * r_lift
        br_rx = 0.10 - 0.38 * l_lift
        _key_bone(arm_obj, "pelvis", fr, rot=(0.07, 0, 0.04 * ph), loc=(0, 0, 0.020 * s + bob))
        _key_bone(arm_obj, "spine", fr, rot=(0.05, 0, -0.03 * ph))
        _key_bone(arm_obj, "chest", fr, rot=(0.03, 0, -0.02 * ph))
        _key_bone(arm_obj, "head", fr, rot=(-0.10 + 0.025 * abs(ph), 0, 0.04 * ph))
        _key_bone(arm_obj, "ear_L", fr, rot=(0.05 * abs(ph), 0, 0))
        _key_bone(arm_obj, "ear_R", fr, rot=(0.05 * abs(ph), 0, 0))
        _key_bone(arm_obj, "front_leg_L", fr, rot=(fl_rx, 0,  0.15 + 0.04 * l_lift))
        _key_bone(arm_obj, "front_paw_L", fr, rot=(fl_paw_rx, 0, 0))
        _key_bone(arm_obj, "front_leg_R", fr, rot=(fr_rx, 0, -0.15 - 0.04 * r_lift))
        _key_bone(arm_obj, "front_paw_R", fr, rot=(fr_paw_rx, 0, 0))
        _key_bone(arm_obj, "back_leg_L",  fr, rot=(bl_rx, 0,  0.14))
        _key_bone(arm_obj, "back_leg_R",  fr, rot=(br_rx, 0, -0.14))
        _key_bone(arm_obj, "bell", fr, rot=(0.11 * abs(ph), 0.22 * ph, 0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0.12, 0, 0.22 * ph))
        _key_bone(arm_obj, "tail_02", fr, rot=(0, 0.18 * ph, 0.22 * ph))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, 0.20 * ph, 0.18 * ph))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "walk")
    _new_shape_action(expr_objs, "walk", {
        "blink": [(1, 0.0), (32, 0.0)],
        "happy": [(1, 0.0), (32, 0.0)],
        "meow":  [(1, 0.0), (32, 0.0)],
        "sad":   [(1, 0.0), (32, 0.0)],
    })

    # 6. eat (48 frames = 1.6s loop: cheerful head bobbing down toward food/water bowl + nibbling mouth!)
    act = _new_nla_action(arm_obj, "eat", 1, 48)
    for fr, dip, chew, wag in [
        (1,  0.0, 0.0, -0.18),
        (12, 1.0, 1.0,  0.22),
        (24, 0.45, 0.0, -0.18),
        (36, 1.0, 1.0,  0.22),
        (48, 0.0, 0.0, -0.18),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, rot=(0.05, 0, 0), loc=(0, 0, -0.008 * s * dip))
        _key_bone(arm_obj, "spine", fr, rot=(0.12 + 0.08 * dip, 0, 0))
        _key_bone(arm_obj, "chest", fr, rot=(0.08 + 0.06 * dip, 0, 0))
        _key_bone(arm_obj, "head", fr, rot=(0.24 + 0.20 * dip, 0, wag * 0.14))
        _key_bone(arm_obj, "ear_L", fr, rot=(-0.06, 0, 0.05))
        _key_bone(arm_obj, "ear_R", fr, rot=(-0.06, 0, -0.05))
        _key_bone(arm_obj, "bell", fr, rot=(0.10 * dip, wag * 0.45, 0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0.08, 0, wag * 1.1))
        _key_bone(arm_obj, "tail_02", fr, rot=(0, wag * 0.7, wag * 0.9))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, wag * 0.9, wag * 0.8))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "eat")
    _new_shape_action(expr_objs, "eat", {
        "blink": [(1, 0.0), (48, 0.0)],
        "happy": [(1, 0.0), (48, 0.0)],
        "meow":  [(1, 0.0), (8, 0.9), (16, 0.0), (24, 0.0), (32, 0.9), (40, 0.0), (48, 0.0)],
        "sad":   [(1, 0.0), (48, 0.0)],
    })

    # 7. dig_toilet (40 frames = 1.33s loop: rapid cute alternating front-paw scooping in garden dirt!)
    act = _new_nla_action(arm_obj, "dig_toilet", 1, 40)
    for fr, l_dig, r_dig, sway in [
        (1,  0.0, 1.0, -0.15),
        (10, 1.0, 0.0,  0.15),
        (20, 0.0, 1.0, -0.15),
        (30, 1.0, 0.0,  0.15),
        (40, 0.0, 1.0, -0.15),
    ]:
        _reset_pose(arm_obj)
        _key_bone(arm_obj, "pelvis", fr, rot=(0.10, 0, 0.04 * sway), loc=(0, 0, 0.016 * s))
        _key_bone(arm_obj, "spine", fr, rot=(0.10, 0, -0.04 * sway))
        _key_bone(arm_obj, "chest", fr, rot=(0.06, 0, 0))
        _key_bone(arm_obj, "head", fr, rot=(0.20, 0, 0.08 * sway))
        _key_bone(arm_obj, "front_leg_L", fr, rot=(-0.38 - 0.80 * l_dig, 0,  0.22))
        _key_bone(arm_obj, "front_paw_L", fr, rot=(0.25 + 0.30 * l_dig, 0, 0))
        _key_bone(arm_obj, "front_leg_R", fr, rot=(-0.38 - 0.80 * r_dig, 0, -0.22))
        _key_bone(arm_obj, "front_paw_R", fr, rot=(0.25 + 0.30 * r_dig, 0, 0))
        _key_bone(arm_obj, "bell", fr, rot=(0.14, sway * 0.7, 0))
        _key_bone(arm_obj, "tail_01", fr, rot=(0.18, 0, sway * 1.1))
        _key_bone(arm_obj, "tail_02", fr, rot=(0.10, sway * 0.6, sway))
        _key_bone(arm_obj, "tail_03", fr, rot=(0, sway * 0.8, sway * 0.8))
        _key_all_rest(arm_obj, fr)
    _push_nla(arm_obj, act, "dig_toilet")
    _new_shape_action(expr_objs, "dig_toilet", {
        "blink": [(1, 0.0), (40, 0.0)],
        "happy": [(1, 0.0), (40, 0.0)],
        "meow":  [(1, 0.0), (40, 0.0)],
        "sad":   [(1, 0.0), (40, 0.0)],
    })

    # Always reset rig to clean neutral rest pose before saving .blend!
    _reset_pose(arm_obj)


# ---------------------------------------------------------------------------
# Cat Configs (faithful to images/8054.jpg)
# ---------------------------------------------------------------------------

CAT_CONFIGS = {
    "kuro": {
        "id": "kuro",
        "name": "kuro_cat",
        "scale": 0.85,
        # Head (wide cute chibi oval)
        "head_rx": 0.172,
        "head_ry": 0.136,
        "head_rz": 0.132,
        "head_z": 0.352,
        # Ears (large rounded triangles sitting closely on crown)
        "ear_w": 0.088,
        "ear_h": 0.118,
        "ear_thick": 0.044,
        "ear_x": 0.082,
        "ear_tilt_deg": 10.0,
        # Eyes (EXTRA LARGE closely-spaced bright anime eyes!)
        "eye_x_frac": 0.36,
        "eye_z_frac": -0.05,
        "eye_rx_frac": 0.285,
        "eye_rz_frac": 0.385,
        # Body (compact cute sitting torso)
        "body_rx": 0.132,
        "body_ry": 0.118,
        "body_rz": 0.130,
        # Collar, Bell, Tuft
        "collar_z": 0.232,
        "collar_rx": 0.095,
        "collar_ry": 0.084,
        "collar_band_r": 0.015,
        "bell_r": 0.029,
        "tuft_rx": 0.068,
        "tuft_ry": 0.036,
        "tuft_rz": 0.040,
        # Tail (curves up playfully to viewer right +X with wavy white tip)
        "tail_pts": [
            (0.02, 0.11, 0.055),
            (0.11, 0.10, 0.095),
            (0.18, 0.08, 0.165),
            (0.21, 0.06, 0.255),
        ],
        "tail_r": 0.027,
        # Materials
        "head_albedo": "kuro_head_albedo.png",
        "body_albedo": "kuro_body_albedo.png",
        "tail_albedo": "kuro_tail_albedo.png",
        "eye_albedo": "kuro_eye.png",
        "collar_hex": "#C93628",
        "ear_inner_hex": "#EB729B",
        "line_hex": "#1B1620",
        "whisker_hex": "#1C1A22",
        "fur_roughness": 0.86,
        "tuft_hex": "#FFFBF4",
    },
    "buchi": {
        "id": "buchi",
        "name": "buchi_cat",
        "scale": 1.00,
        # Head (plump cute chibi oval)
        "head_rx": 0.168,
        "head_ry": 0.138,
        "head_rz": 0.134,
        "head_z": 0.354,
        # Ears (large rounded triangles; left ear white, right ear orange via head UV!)
        "ear_w": 0.086,
        "ear_h": 0.114,
        "ear_thick": 0.044,
        "ear_x": 0.082,
        "ear_tilt_deg": 9.0,
        # Eyes (big glossy espresso oval anime eyes)
        "eye_x_frac": 0.35,
        "eye_z_frac": -0.02,
        "eye_rx_frac": 0.220,
        "eye_rz_frac": 0.315,
        # Body (cuddly plump sitting pear body)
        "body_rx": 0.138,
        "body_ry": 0.122,
        "body_rz": 0.134,
        # Collar, Bell, Tuft
        "collar_z": 0.234,
        "collar_rx": 0.100,
        "collar_ry": 0.088,
        "collar_band_r": 0.017,
        "bell_r": 0.031,
        "tuft_rx": 0.072,
        "tuft_ry": 0.038,
        "tuft_rz": 0.042,
        # Tail (graceful tall S-curve creamy-white tail on viewer right +X)
        "tail_pts": [
            (0.02, 0.115, 0.055),
            (0.13, 0.105, 0.105),
            (0.19, 0.085, 0.215),
            (0.20, 0.070, 0.340),
        ],
        "tail_r": 0.026,
        # Materials
        "head_albedo": "buchi_head_albedo.png",
        "body_albedo": "buchi_body_albedo.png",
        "tail_albedo": None,
        "eye_albedo": "buchi_eye.png",
        "collar_hex": "#DB4A26",
        "ear_inner_hex": "#F07BA4",
        "line_hex": "#3B2822",
        "whisker_hex": "#3D2D28",
        "fur_roughness": 0.87,
        "tuft_hex": "#FFFFFF",
    },
}


def build_cat(cat_key: str, collection=None, offset_x: float = 0.0) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    cfg = CAT_CONFIGS[cat_key]
    s = cfg["scale"]
    if collection is None:
        collection = bpy.context.scene.collection

    # Materials (omit bump_file so glTF never exports grayscale heightmap as broken tangent-space normalTexture)
    mat_head = make_textured_material(f"{cat_key}_fur_head", albedo_file=cfg["head_albedo"], roughness=cfg["fur_roughness"], specular=0.22, bump_file=None, sheen=0.45)
    mat_body = make_textured_material(f"{cat_key}_fur_body", albedo_file=cfg["body_albedo"], roughness=cfg["fur_roughness"], specular=0.22, bump_file=None, sheen=0.45)
    if cat_key == "kuro":
        mat_leg = make_textured_material("kuro_fur_leg", albedo_file="kuro_leg_albedo.png", roughness=cfg["fur_roughness"], specular=0.22, bump_file=None, sheen=0.45)
    else:
        mat_leg = mat_body
    if cfg["tail_albedo"]:
        mat_tail = make_textured_material(f"{cat_key}_fur_tail", albedo_file=cfg["tail_albedo"], roughness=cfg["fur_roughness"], specular=0.22, bump_file=None, sheen=0.45)
    else:
        mat_tail = make_textured_material(f"{cat_key}_fur_tail", base_hex="#FFF8EF", roughness=cfg["fur_roughness"], specular=0.22, bump_file=None, sheen=0.45)
    mat_tuft = make_textured_material(f"{cat_key}_fur_tuft", base_hex=cfg["tuft_hex"], roughness=0.90, specular=0.18, bump_file=None, sheen=0.55)
    mat_eye = make_textured_material(f"{cat_key}_eye", albedo_file=cfg["eye_albedo"], roughness=0.07, specular=0.75, coat=0.85, emission_strength=0.18)
    mat_ear_in = make_textured_material(f"{cat_key}_ear_inner", base_hex=cfg["ear_inner_hex"], roughness=0.72, specular=0.20, sheen=0.25)
    mat_pad = make_textured_material(f"{cat_key}_paw_pad", albedo_file="paw_pad_albedo.png", roughness=0.38, specular=0.45)
    mat_collar = make_textured_material(f"{cat_key}_collar", base_hex=cfg["collar_hex"], roughness=0.52, specular=0.35)
    mat_bell = make_textured_material(f"{cat_key}_bell_gold", base_hex="#F7C948", roughness=0.22, metallic=0.88, specular=0.75)
    mat_slit = make_textured_material(f"{cat_key}_bell_slit", base_hex="#2E2018", roughness=0.85, specular=0.10)
    mat_line = make_textured_material(f"{cat_key}_line", base_hex=cfg["line_hex"], roughness=0.55, specular=0.20)
    mat_whisker = make_textured_material(f"{cat_key}_whisker", base_hex=cfg["whisker_hex"], roughness=0.55, specular=0.20)
    mat_tongue = make_textured_material(f"{cat_key}_mouth_pink", albedo_file="mouth_open_albedo.png", roughness=0.42, specular=0.25)
    mat_nose = make_textured_material(f"{cat_key}_nose_pink", base_hex="#F493AA", roughness=0.38, specular=0.35)
    mat_tear = make_textured_material(f"{cat_key}_tear", base_hex="#8CE4FF", roughness=0.06, specular=0.75, coat=0.90, emission_strength=0.28)

    # Geometry
    head_obj, head_center, head_r = build_head(cfg, mat_head, collection)
    ear_L, ear_in_L = build_ear(cfg, +1, head_center, head_r, mat_head, mat_ear_in, collection)
    ear_R, ear_in_R = build_ear(cfg, -1, head_center, head_r, mat_head, mat_ear_in, collection)

    # Eyes (glossy curved ovals) + anime blink/sleep arcs + happy ^ ^ arcs
    expr_objs: list[bpy.types.Object] = []
    eye_objs: list[bpy.types.Object] = []
    for side, label in [(1, "L"), (-1, "R")]:
        ex = side * cfg["eye_x_frac"]
        ez = cfg["eye_z_frac"]
        erx = cfg["eye_rx_frac"]
        erz = cfg["eye_rz_frac"]
        eye_o = build_curved_eye_patch(
            f"{cat_key}_eye_{label}", head_center, head_r,
            ex, ez, erx, erz, offset=0.0028 * s, mat=mat_eye, col=collection,
        )
        # Hide normal eye smoothly when blink or happy morph is triggered
        basis = eye_o.shape_key_add(name="Basis")
        for kname in ("blink", "happy"):
            sk = eye_o.shape_key_add(name=kname)
            c = sum((v.co for v in eye_o.data.vertices), Vector((0, 0, 0))) / len(eye_o.data.vertices)
            tuck_dir = (head_center - c).normalized()
            for i, v in enumerate(eye_o.data.vertices):
                sk.data[i].co = c + (v.co - c) * 0.12 + tuck_dir * 0.032
        eye_objs.append(eye_o)
        expr_objs.append(eye_o)

        # Blink / Sleep peaceful curved lash (︶)
        pts_blink = []
        for i in range(13):
            t = i / 12.0
            pts_blink.append((ex + (t - 0.5) * erx * 1.65, ez - 0.04 * erz - 0.25 * erz * math.sin(t * math.pi)))
        b_arc = build_expression_arc(f"{cat_key}_eye_blink_{label}", head_center, head_r, pts_blink, 0.0085 * s, 0.005 * s, mat_line, collection)
        add_hide_shape_key(b_arc, "blink", head_center, hide_by_default=True)
        expr_objs.append(b_arc)

        # Happy joyful smiling arc (^)
        pts_happy = []
        for i in range(13):
            t = i / 12.0
            pts_happy.append((ex + (t - 0.5) * erx * 1.65, ez - 0.08 * erz + 0.36 * erz * math.sin(t * math.pi)))
        h_arc = build_expression_arc(f"{cat_key}_eye_happy_{label}", head_center, head_r, pts_happy, 0.009 * s, 0.005 * s, mat_line, collection)
        add_hide_shape_key(h_arc, "happy", head_center, hide_by_default=True)
        expr_objs.append(h_arc)

        # Cute pale-blue anime teardrop at lower outer rim of eye when sad (NO eyebrows!)
        tear_o = build_curved_eye_patch(
            f"{cat_key}_eye_tear_{label}", head_center, head_r,
            ex + side * erx * 0.58, ez - erz * 0.78,
            erx * 0.27, erz * 0.23,
            offset=0.0052 * s, mat=mat_tear, col=collection,
        )
        add_hide_shape_key(tear_o, "sad", head_center, hide_by_default=True)
        expr_objs.append(tear_o)

    mouth_dict = build_mouth_and_nose(cfg, head_center, head_r, mat_line, mat_nose, mat_tongue, collection)
    if "mouth_closed" in mouth_dict:
        expr_objs.append(mouth_dict["mouth_closed"])
    if "mouth_sad" in mouth_dict:
        expr_objs.append(mouth_dict["mouth_sad"])
    expr_objs.append(mouth_dict["mouth_open"])
    whiskers = build_whiskers(cfg, head_center, head_r, mat_whisker, collection)

    body_obj = build_body(cfg, mat_body, collection)
    front_l_obj, front_l_pads, sh_l, pw_fl = build_front_leg(cfg, +1, mat_leg, mat_pad, collection)
    front_r_obj, front_r_pads, sh_r, pw_fr = build_front_leg(cfg, -1, mat_leg, mat_pad, collection)
    back_l_obj, back_l_pads, hip_l, pw_bl = build_back_leg(cfg, +1, mat_leg, mat_pad, collection)
    back_r_obj, back_r_pads, hip_r, pw_br = build_back_leg(cfg, -1, mat_leg, mat_pad, collection)

    cbt = build_collar_bell_tuft(cfg, mat_collar, mat_bell, mat_slit, mat_tuft, collection)
    tail_obj, tail_pts = build_tail(cfg, mat_tail, collection)

    # Armature
    arm_obj = build_armature(
        cfg, head_center, head_r, cbt["bell_center"],
        (sh_l, pw_fl), (sh_r, pw_fr),
        (hip_l, pw_bl), (hip_r, pw_br),
        tail_pts, collection,
    )

    # Smooth analytic weights for organic torso/tail; RIGID head weight so eyes/mouth/whiskers stay 100% glued to face!
    assign_smooth_weights(body_obj, arm_obj, ["pelvis", "spine", "chest", "neck"], sharpness=14.0)
    assign_rigid_weight(head_obj, arm_obj, "head")
    assign_smooth_weights(tail_obj, arm_obj, ["tail_01", "tail_02", "tail_03", "tail_04"], sharpness=22.0)

    # Rigid weights for crisp non-warping accessories, features & paw pads
    assign_rigid_weight(ear_L, arm_obj, "ear_L")
    assign_rigid_weight(ear_in_L, arm_obj, "ear_L")
    assign_rigid_weight(ear_R, arm_obj, "ear_R")
    assign_rigid_weight(ear_in_R, arm_obj, "ear_R")
    for o in expr_objs:
        assign_rigid_weight(o, arm_obj, "head")
    if "nose" in mouth_dict:
        assign_rigid_weight(mouth_dict["nose"], arm_obj, "head")
    for o in whiskers:
        assign_rigid_weight(o, arm_obj, "head")
    assign_rigid_weight(cbt["collar"], arm_obj, "chest")
    assign_rigid_weight(cbt["bell"], arm_obj, "bell")
    assign_rigid_weight(cbt["tuft"], arm_obj, "chest")

    assign_smooth_weights(front_l_obj, arm_obj, ["front_leg_L", "front_paw_L"], sharpness=28.0)
    assign_smooth_weights(front_r_obj, arm_obj, ["front_leg_R", "front_paw_R"], sharpness=28.0)
    assign_smooth_weights(back_l_obj, arm_obj, ["back_leg_L", "back_paw_L"], sharpness=26.0)
    assign_smooth_weights(back_r_obj, arm_obj, ["back_leg_R", "back_paw_R"], sharpness=26.0)

    for p in front_l_pads:
        assign_rigid_weight(p, arm_obj, "front_paw_L")
    for p in front_r_pads:
        assign_rigid_weight(p, arm_obj, "front_paw_R")
    for p in back_l_pads:
        assign_rigid_weight(p, arm_obj, "back_paw_L")
    for p in back_r_pads:
        assign_rigid_weight(p, arm_obj, "back_paw_R")

    # Animations (5 named NLA clips + matching shape key tracks)
    build_animations(arm_obj, expr_objs, cfg)

    if offset_x != 0.0:
        arm_obj.location.x = offset_x

    return arm_obj, expr_objs


def verify_glb(glb_path: str) -> None:
    with open(glb_path, "rb") as f:
        magic, ver, length = struct.unpack("<4sII", f.read(12))
        chunk_len, chunk_type = struct.unpack("<II", f.read(8))
        data = json.loads(f.read(chunk_len).decode("utf-8"))
    size_mb = os.path.getsize(glb_path) / (1024 * 1024)
    anims = sorted({a.get("name", "") for a in data.get("animations", [])})
    morph_meshes = [m.get("name") for m in data.get("meshes", []) if m.get("extras", {}).get("targetNames")]
    print(f"Verified {os.path.basename(glb_path)}: {size_mb:.2f} MB | skins={len(data.get('skins', []))} | meshes={len(data.get('meshes', []))} | morph_meshes={len(morph_meshes)} | animations={anims}")


def build_and_export_single(cat_key: str) -> None:
    clear_scene()
    arm_obj, _ = build_cat(cat_key)

    os.makedirs(BLEND_DIR, exist_ok=True)
    os.makedirs(GLB_DIR, exist_ok=True)
    blend_path = os.path.join(BLEND_DIR, f"{cat_key}_cat.blend")
    glb_path = os.path.join(GLB_DIR, f"{cat_key}_cat.glb")

    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved {blend_path}")

    # Optimize embedded textures via WebP for tiny crisp single-HTML bundle (fallback to AUTO)
    try:
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            export_image_format="WEBP",
            export_image_quality=88,
            export_animations=True,
            export_nla_strips=True,
            export_nla_strips_merged_animation_name="merged",
            export_animation_mode="NLA_TRACKS",
            export_morph=True,
            export_morph_normal=True,
            export_apply=False,
            export_yup=True,
        )
    except Exception as exc:
        print(f"WEBP export unavailable ({exc}), falling back to AUTO")
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            export_image_format="AUTO",
            export_animations=True,
            export_nla_strips=True,
            export_nla_strips_merged_animation_name="merged",
            export_animation_mode="NLA_TRACKS",
            export_morph=True,
            export_morph_normal=True,
            export_apply=False,
            export_yup=True,
        )
    verify_glb(glb_path)


def build_showcase_blend() -> None:
    clear_scene()
    col_k = bpy.data.collections.new("kuro_cat")
    col_b = bpy.data.collections.new("buchi_cat")
    bpy.context.scene.collection.children.link(col_k)
    bpy.context.scene.collection.children.link(col_b)
    build_cat("kuro", collection=col_k, offset_x=-0.27)
    build_cat("buchi", collection=col_b, offset_x=0.25)

    path = os.path.join(BLEND_DIR, "both_cats_showcase.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print(f"Saved {path}")


def main() -> None:
    targets = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["kuro", "buchi", "showcase"]
    for t in targets:
        if t in ("kuro", "buchi"):
            build_and_export_single(t)
        elif t == "showcase":
            build_showcase_blend()
    print("All cat builds finished successfully!")


if __name__ == "__main__":
    main()
