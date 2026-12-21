"""Railway corridor, lighting, fog, and sky. Visual only."""

from __future__ import annotations

import random

from panda3d.core import (
    AmbientLight,
    DirectionalLight,
    Fog,
    NodePath,
    Vec4,
)

from viewer import constants as C
from viewer.geometry import MeshBuilder, make_box
from viewer.textures import TextureBank


def setup_atmosphere(render: NodePath) -> None:
    ambient = AmbientLight("ambient")
    ambient.setColor(Vec4(0.38, 0.42, 0.50, 1))
    render.setLight(render.attachNewNode(ambient))

    # Hemisphere stand-in: cool sky fill from above + warm sun.
    sky_fill = DirectionalLight("sky_fill")
    sky_fill.setColor(Vec4(0.28, 0.38, 0.55, 1))
    sky_np = render.attachNewNode(sky_fill)
    sky_np.setHpr(0, -90, 0)
    render.setLight(sky_np)

    sun = DirectionalLight("sun")
    sun.setColor(Vec4(0.98, 0.92, 0.80, 1))
    sun_np = render.attachNewNode(sun)
    sun_np.setHpr(40, -48, 0)
    render.setLight(sun_np)

    bounce = DirectionalLight("bounce")
    bounce.setColor(Vec4(0.18, 0.16, 0.12, 1))
    bounce_np = render.attachNewNode(bounce)
    bounce_np.setHpr(-130, -15, 0)
    render.setLight(bounce_np)

    fog = Fog("atmosphere")
    fog.setColor(*C.FOG_COLOR[:3])
    fog.setExpDensity(0.0065)
    render.setFog(fog)


def build_sky(parent: NodePath, textures: TextureBank) -> NodePath:
    sky = parent.attachNewNode("sky")
    b = MeshBuilder("sky_dome")
    b.add_sphere(120.0, (1, 1, 1, 1), stacks=12, slices=18)
    np = b.attach(sky, name="sky_dome", texture=textures.sky, unlit=True, two_sided=True)
    np.setLightOff(1)
    np.setFogOff(1)
    np.setBin("background", 0)
    np.setDepthWrite(False)
    np.setScale(1.0, 1.0, 0.62)
    np.setZ(10)

    # Far backdrop so the horizon still reads if the dome is clipped.
    card = MeshBuilder("sky_card")
    card.add_quad(
        (-90, 0, -8),
        (90, 0, -8),
        (90, 0, 48),
        (-90, 0, 48),
        (0, -1, 0),
        (1, 1, 1, 1),
        uv_scale=(1.0, 1.0),
    )
    cnp = card.attach(sky, name="sky_card", texture=textures.sky, unlit=True, two_sided=True)
    cnp.setPos(0, 95, 8)
    cnp.setLightOff(1)
    cnp.setFogOff(1)
    cnp.setBin("background", 1)
    cnp.setDepthWrite(False)
    return sky


def draw_track_row(
    parent: NodePath,
    row_i: int,
    y: float,
    num_lanes: int,
    textures: TextureBank,
    lane_x_fn,
) -> NodePath:
    seg = parent.attachNewNode(f"seg_{row_i}")
    bed = MeshBuilder("bed")
    bed.add_box(
        C.TRACK_HALF_WIDTH * 2.15,
        C.ROW_LENGTH * 0.99,
        0.14,
        C.BALLAST,
        pos=(0, y, -0.02),
        uv_scale=(3.0, 2.0),
    )
    bed.attach(seg, name="bed", texture=textures.ballast)

    ties = MeshBuilder("ties")
    n_ties = 4
    for i in range(n_ties):
        ty = y - C.ROW_LENGTH * 0.38 + i * (C.ROW_LENGTH * 0.76 / max(1, n_ties - 1))
        ties.add_box(C.TRACK_HALF_WIDTH * 1.85, 0.22, 0.08, C.TIE, pos=(0, ty, 0.06), uv_scale=(2.0, 0.4))
    ties.attach(seg, name="ties", texture=textures.wood)

    rails = MeshBuilder("rails")
    for lane in range(num_lanes):
        x = lane_x_fn(lane, num_lanes)
        for side in (-0.52, 0.52):
            rails.add_box(0.08, C.ROW_LENGTH * 0.98, 0.10, C.RAIL, pos=(x + side, y, 0.13), uv_scale=(0.3, 4.0))
            rails.add_box(0.12, C.ROW_LENGTH * 0.98, 0.035, C.RAIL_HEAD, pos=(x + side, y, 0.19))
    rails.attach(seg, name="rails", texture=textures.steel)

    # Catenary every 4 rows
    if row_i % 4 == 0:
        _catenary_portal(seg, y, textures)
    if row_i % 6 == 0:
        _lamp(seg, y, side=-1)
        _lamp(seg, y + 1.2, side=1)
    if row_i % 8 == 3:
        _signal(seg, y)
    return seg


def _catenary_portal(parent: NodePath, y: float, textures: TextureBank) -> None:
    b = MeshBuilder("catenary")
    half = C.TRACK_HALF_WIDTH + 0.55
    for sx in (-half, half):
        b.add_cylinder(0.07, 5.4, (0.35, 0.36, 0.38, 1), pos=(sx, y, 2.7), segments=8)
        b.add_box(0.18, 0.18, 0.12, (0.25, 0.26, 0.28, 1), pos=(sx, y, 5.35))
    b.add_box(half * 2.0, 0.08, 0.08, (0.30, 0.31, 0.33, 1), pos=(0, y, 5.35))
    # Contact wires over each lane
    for lane in range(3):
        x = (lane - 1) * C.LANE_WIDTH
        b.add_box(0.025, C.ROW_LENGTH * 4.0, 0.025, (0.55, 0.45, 0.22, 1), pos=(x, y + C.ROW_LENGTH * 1.5, 4.85))
        b.add_cylinder(0.012, 0.45, (0.4, 0.4, 0.42, 1), pos=(x, y, 5.08), segments=6)
    b.attach(parent, name="catenary", texture=textures.steel)


def _lamp(parent: NodePath, y: float, side: int) -> None:
    x = side * (C.TRACK_HALF_WIDTH + 1.15)
    b = MeshBuilder("lamp")
    b.add_cylinder(0.05, 3.4, (0.18, 0.18, 0.20, 1), pos=(x, y, 1.7), segments=8)
    b.add_box(0.08, 0.45, 0.06, (0.18, 0.18, 0.20, 1), pos=(x - side * 0.18, y, 3.35))
    b.add_sphere(0.12, (1.0, 0.92, 0.65, 1), pos=(x - side * 0.38, y, 3.28), stacks=5, slices=8)
    np = b.attach(parent, name=f"lamp_{side}")
    glow = MeshBuilder("lamp_glow")
    glow.add_sphere(0.16, (1.0, 0.9, 0.55, 0.45), pos=(x - side * 0.38, y, 3.28), stacks=5, slices=8)
    g = glow.attach(parent, name="lamp_glow", transparent=True, unlit=True)
    g.setLightOff(1)


def _signal(parent: NodePath, y: float) -> None:
    x = C.TRACK_HALF_WIDTH + 0.7
    b = MeshBuilder("signal")
    b.add_cylinder(0.045, 2.6, (0.2, 0.2, 0.22, 1), pos=(x, y, 1.3), segments=7)
    b.add_box(0.18, 0.12, 0.55, (0.08, 0.08, 0.09, 1), pos=(x, y, 2.55))
    b.add_sphere(0.06, (0.15, 0.85, 0.25, 1), pos=(x, y - 0.07, 2.70), stacks=4, slices=6)
    b.add_sphere(0.06, (0.85, 0.15, 0.12, 1), pos=(x, y - 0.07, 2.42), stacks=4, slices=6)
    np = b.attach(parent, name="signal")
    np.setLightOff(1)


def build_city_strip(
    parent: NodePath,
    textures: TextureBank,
    y0: float,
    y1: float,
    seed: int = 17,
) -> None:
    rng = random.Random(seed)
    # Ground beyond the corridor
    make_box(
        parent,
        (C.TRACK_HALF_WIDTH * 10.0, (y1 - y0) + 20.0, 0.18),
        (0.28, 0.30, 0.26, 1),
        pos=(0, (y0 + y1) * 0.5, -0.12),
        name="ground",
        texture=textures.concrete,
    )
    for side in (-1, 1):
        plat = MeshBuilder(f"platform_{side}")
        plat.add_box(
            1.7,
            (y1 - y0) + 8.0,
            0.28,
            C.PLATFORM,
            pos=(side * (C.TRACK_HALF_WIDTH + 1.05), (y0 + y1) * 0.5, 0.10),
            uv_scale=(2.0, 18.0),
        )
        plat.add_box(
            0.12,
            (y1 - y0) + 8.0,
            0.04,
            C.PLATFORM_EDGE,
            pos=(side * (C.TRACK_HALF_WIDTH + 0.28), (y0 + y1) * 0.5, 0.26),
        )
        plat.attach(parent, name=f"platform_{side}", texture=textures.platform)

        y = y0
        fi = 0
        while y < y1:
            w = rng.uniform(3.4, 6.4)
            d = rng.uniform(4.5, 8.5)
            h = rng.uniform(9.0, 24.0)
            x = side * (C.TRACK_HALF_WIDTH + 5.4 + w * 0.5 + rng.uniform(0.2, 1.8))
            wall = C.BUILDING_COLORS[fi % len(C.BUILDING_COLORS)]
            fi += 1
            b = MeshBuilder("bldg")
            b.add_box(w, d, h, wall, pos=(x, y + d * 0.5, h * 0.5))
            b.add_box(w * 1.04, d * 1.04, 0.22, (0.18, 0.18, 0.20, 1), pos=(x, y + d * 0.5, h + 0.08))
            # Track-facing windows so the skyline reads as architecture, not stripes.
            face_x = x - side * (w * 0.5 + 0.03)
            cols = max(2, int(w / 1.15))
            rows_n = max(3, int(h / 1.7))
            for rz in range(rows_n):
                for cx in range(cols):
                    wx = face_x
                    wy = y + 0.55 + cx * ((d - 1.1) / max(1, cols - 1) if cols > 1 else 0)
                    wz = 1.1 + rz * ((h - 2.0) / max(1, rows_n - 1) if rows_n > 1 else 0)
                    lit = rng.random() < 0.45
                    colr = (0.95, 0.82, 0.42, 1) if lit and rng.random() < 0.7 else (
                        (0.55, 0.75, 0.95, 1) if lit else (0.07, 0.09, 0.12, 1)
                    )
                    b.add_box(0.06, 0.55, 0.72, colr, pos=(wx, wy, wz))
            np = b.attach(parent, name="bldg")
            y += d + rng.uniform(0.8, 2.6)
