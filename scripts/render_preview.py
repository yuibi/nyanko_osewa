"""Render multi-angle Cycles studio verification images of kuro_cat and buchi_cat.

Outputs into renders/:
  - 01_front_pair.png        (matching images/8054.jpg camera angle)
  - 02_three_quarter_pair.png
  - 03_back_pair.png
  - 04_paw_meow_closeup.png  (both cats raising front paw to show 5 pink 肉球 & meowing!)
  - 05_expressions_grid.png  (happy_pet left, sleep right)
"""

from __future__ import annotations

import math
import os
import sys

import bpy
from mathutils import Vector
from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND_PATH = os.path.join(ROOT_DIR, "assets", "blender", "both_cats_showcase.blend")
RENDER_DIR = os.path.join(ROOT_DIR, "renders")


def setup_studio(scene: bpy.types.Scene, samples: int = 48, res: tuple[int, int] = (1024, 720)) -> bpy.types.Object:
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    used_gpu = False
    for dev_type in ("CUDA",):
        prefs.compute_device_type = dev_type
        for d in prefs.devices:
            if d.type == dev_type:
                d.use = True
                used_gpu = True
    scene.cycles.device = "GPU" if used_gpu else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False  # Keep fast & compatible across headless wheels
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Bright pastel warm cream view transform
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.15

    # Warm pastel studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.94, 0.90, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.95

    # Soft seamless floor disc catching cute contact shadows
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=4.0, depth=0.04, location=(0, 0, -0.02))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("StudioFloorMat")
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.88, 0.82, 0.74, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.92
    floor.data.materials.append(fmat)

    # 3-point soft anime lighting
    def add_area(name: str, loc: tuple[float, float, float], target: tuple[float, float, float], energy: float, size: float, color: tuple[float, float, float]):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        scene.collection.objects.link(lobj)
        lobj.location = Vector(loc)
        direction = Vector(target) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Warm key from front-left-high
    add_area("KeyLight", (-1.4, -2.0, 1.9), (0, 0, 0.24), energy=95.0, size=1.8, color=(1.0, 0.96, 0.90))
    # Soft pastel cool fill from front-right
    add_area("FillLight", (1.9, -1.6, 1.1), (0, 0, 0.24), energy=48.0, size=2.2, color=(0.88, 0.93, 1.0))
    # Rim light from back-top (makes Kuro's velvety charcoal ears & silhouette POP!)
    add_area("RimLight", (0.2, 2.0, 1.5), (0, 0, 0.26), energy=75.0, size=1.6, color=(1.0, 0.95, 0.92))

    # Camera
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 52.0
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def aim_camera(cam: bpy.types.Object, loc: tuple[float, float, float], target: tuple[float, float, float], lens: float = 52.0) -> None:
    cam.data.lens = lens
    cam.location = Vector(loc)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def set_cat_clip(cat_prefix: str, clip_name: str, frame: int) -> None:
    """Reset pose cleanly, mute all NLA tracks except clip_name, then evaluate frame."""
    for obj in bpy.data.objects:
        if obj.name.startswith(cat_prefix):
            if obj.type == "ARMATURE":
                for pb in obj.pose.bones:
                    pb.location = (0, 0, 0)
                    pb.rotation_euler = (0, 0, 0)
                    pb.scale = (1, 1, 1)
            if obj.animation_data and obj.animation_data.nla_tracks:
                for tr in obj.animation_data.nla_tracks:
                    tr.mute = (tr.name != clip_name)
            if obj.type == "MESH" and obj.data.shape_keys and obj.data.shape_keys.animation_data:
                for tr in obj.data.shape_keys.animation_data.nla_tracks:
                    tr.mute = (tr.name != clip_name)
    bpy.context.scene.frame_set(frame)


def render_to(cam: bpy.types.Object, filename: str, loc, target, lens: float = 52.0, res: tuple[int, int] | None = None) -> str:
    scene = bpy.context.scene
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    aim_camera(cam, loc, target, lens=lens)
    path = os.path.join(RENDER_DIR, filename)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"Rendered {path}")
    return path


def main() -> None:
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene
    cam = setup_studio(scene, samples=48, res=(1024, 680))

    # 1. Front pair (idle_sit, matching images/8054.jpg)
    set_cat_clip("kuro", "idle_sit", 12)
    set_cat_clip("buchi", "idle_sit", 12)
    render_to(cam, "01_front_pair.png", (0.0, -1.78, 0.34), (0.0, 0.0, 0.25), lens=50.0)

    # 2. 3/4 view
    render_to(cam, "02_three_quarter_pair.png", (-1.15, -1.45, 0.56), (0.0, 0.02, 0.24), lens=48.0)

    # 3. Back view
    render_to(cam, "03_back_pair.png", (0.25, 1.75, 0.48), (0.0, 0.02, 0.24), lens=48.0)

    # 4. Paw meow closeup (both raising front paw R to display 5 pink 肉球 + open meow mouth!)
    set_cat_clip("kuro", "show_paw_meow", 24)
    set_cat_clip("buchi", "show_paw_meow", 24)
    render_to(cam, "04_paw_meow_closeup.png", (-0.02, -1.42, 0.34), (-0.01, -0.05, 0.26), lens=55.0)

    # 5. Expressions grid: happy_pet (left) & sleep (right)
    set_cat_clip("kuro", "happy_pet", 15)
    set_cat_clip("buchi", "happy_pet", 15)
    p_happy = render_to(cam, "_tmp_happy.png", (0.0, -1.55, 0.36), (0.0, 0.0, 0.27), lens=52.0, res=(800, 520))

    set_cat_clip("kuro", "sleep", 45)
    set_cat_clip("buchi", "sleep", 45)
    p_sleep = render_to(cam, "_tmp_sleep.png", (0.0, -1.55, 0.36), (0.0, 0.0, 0.22), lens=52.0, res=(800, 520))

    im1 = Image.open(p_happy)
    im2 = Image.open(p_sleep)
    grid = Image.new("RGB", (im1.width + im2.width, im1.height))
    grid.paste(im1, (0, 0))
    grid.paste(im2, (im1.width, 0))
    grid_path = os.path.join(RENDER_DIR, "05_expressions_grid.png")
    grid.save(grid_path)
    os.remove(p_happy)
    os.remove(p_sleep)
    print(f"Saved {grid_path}")

    # 6. Walk stride verification strip (peak frames 9 & 25, front-3/4 and side views!)
    walk_paths = []
    for label, fr, loc, tgt in [
        ("f9_34",   9,  (-1.05, -1.28, 0.34), (0.0, 0.0, 0.24)),
        ("f9_side", 9,  (-1.62,  0.02, 0.26), (0.0, 0.0, 0.22)),
        ("f25_34",  25, (-1.05, -1.28, 0.34), (0.0, 0.0, 0.24)),
        ("f25_side",25, (-1.62,  0.02, 0.26), (0.0, 0.0, 0.22)),
    ]:
        set_cat_clip("kuro", "walk", fr)
        set_cat_clip("buchi", "walk", fr)
        walk_paths.append(render_to(cam, f"_tmp_walk_{label}.png", loc, tgt, lens=50.0, res=(560, 420)))
    w_imgs = [Image.open(p) for p in walk_paths]
    w_grid = Image.new("RGB", (sum(im.width for im in w_imgs), w_imgs[0].height))
    x_off = 0
    for im in w_imgs:
        w_grid.paste(im, (x_off, 0))
        x_off += im.width
    w_path = os.path.join(RENDER_DIR, "06_walk_frames.png")
    w_grid.save(w_path)
    for p in walk_paths:
        os.remove(p)
    print(f"Saved {w_path}")

    # 7. Eat head-down closeup (confirm eyes/mouth/whiskers stay 100% glued to face!)
    set_cat_clip("kuro", "eat", 12)
    set_cat_clip("buchi", "eat", 12)
    p_eat_34 = render_to(cam, "_tmp_eat_34.png", (-0.82, -1.22, 0.34), (0.0, -0.02, 0.25), lens=54.0, res=(680, 480))
    p_eat_side = render_to(cam, "_tmp_eat_side.png", (-1.45, -0.05, 0.28), (0.0, -0.04, 0.25), lens=54.0, res=(680, 480))
    e1, e2 = Image.open(p_eat_34), Image.open(p_eat_side)
    e_grid = Image.new("RGB", (e1.width + e2.width, e1.height))
    e_grid.paste(e1, (0, 0))
    e_grid.paste(e2, (e1.width, 0))
    e_path = os.path.join(RENDER_DIR, "07_eat_closeup.png")
    e_grid.save(e_path)
    os.remove(p_eat_34)
    os.remove(p_eat_side)
    print(f"Saved {e_path}")

    # 8. Sleep lying-down + tail clearance + Sad face + Low-angle hidden pads verification strip
    set_cat_clip("kuro", "sleep", 40)
    set_cat_clip("buchi", "sleep", 40)
    p_s1 = render_to(cam, "_tmp_s1.png", (-0.95, -1.25, 0.44), (0.0, 0.0, 0.16), lens=50.0, res=(540, 400))
    p_s2 = render_to(cam, "_tmp_s2.png", (1.25, 0.95, 0.48), (0.0, 0.02, 0.14), lens=50.0, res=(540, 400))
    set_cat_clip("kuro", "idle_sad", 25)
    set_cat_clip("buchi", "idle_sad", 25)
    p_s3 = render_to(cam, "_tmp_s3.png", (0.0, -1.48, 0.34), (0.0, 0.0, 0.25), lens=52.0, res=(540, 400))
    set_cat_clip("kuro", "idle_sit", 12)
    set_cat_clip("buchi", "idle_sit", 12)
    p_s4 = render_to(cam, "_tmp_s4.png", (0.0, -1.12, 0.09), (0.0, -0.05, 0.06), lens=54.0, res=(540, 400))
    s_imgs = [Image.open(p) for p in (p_s1, p_s2, p_s3, p_s4)]
    s_grid = Image.new("RGB", (sum(im.width for im in s_imgs), s_imgs[0].height))
    xo = 0
    for im in s_imgs:
        s_grid.paste(im, (xo, 0))
        xo += im.width
    s_path = os.path.join(RENDER_DIR, "08_sleep_and_sad.png")
    s_grid.save(s_path)
    for p in (p_s1, p_s2, p_s3, p_s4):
        os.remove(p)
    print(f"Saved {s_path}")


if __name__ == "__main__":
    main()
