"""Obstacle / pickup meshes: metro trains, ramps, barriers, coins."""

from __future__ import annotations

from panda3d.core import NodePath, Texture

from viewer import constants as C
from viewer.geometry import MeshBuilder, make_box, make_wedge


def spawn_coin(parent: NodePath, x: float, y: float, z: float, steel: Texture) -> NodePath:
    holder = parent.attachNewNode("coin")
    holder.setPos(x, y, z)
    b = MeshBuilder("coin_mesh")
    # Disc standing in XZ, thin along Y so it reads from the chase camera.
    b.add_cylinder(0.28, 0.06, C.COIN, hpr=(0, 90, 0), segments=16)
    b.add_cylinder(0.20, 0.066, C.COIN_RIM, hpr=(0, 90, 0), segments=16)
    np = b.attach(holder, name="coin_mesh", texture=steel)
    np.setTwoSided(True)
    return holder


def spawn_low_barrier(parent: NodePath, x: float, y: float, hazard: Texture) -> None:
    # Concrete feet + striped plank the runner must jump.
    make_box(parent, (0.16, 0.16, 0.55), (0.35, 0.36, 0.38, 1), pos=(x - 0.78, y, 0.28), name="low_foot_l")
    make_box(parent, (0.16, 0.16, 0.55), (0.35, 0.36, 0.38, 1), pos=(x + 0.78, y, 0.28), name="low_foot_r")
    make_box(
        parent,
        (1.78, 0.18, 0.22),
        (0.95, 0.78, 0.12, 1),
        pos=(x, y, 0.62),
        name="low",
        texture=hazard,
    )
    make_box(
        parent,
        (1.78, 0.18, 0.18),
        (0.12, 0.12, 0.13, 1),
        pos=(x, y, 0.38),
        name="low_beam",
        texture=hazard,
    )


def spawn_high_barrier(parent: NodePath, x: float, y: float, hazard: Texture) -> None:
    """Overhead archway. Node names high_post_l/r and high_overhead are test contracts."""
    panel_h = max(0.25, C.HIGH_BARRIER_H - C.HIGH_BARRIER_CLEARANCE)
    make_box(
        parent,
        (0.18, 0.35, C.HIGH_BARRIER_H),
        C.HIGH_BARRIER_POST,
        pos=(x - 0.85, y, C.HIGH_BARRIER_H * 0.5),
        name="high_post_l",
    )
    make_box(
        parent,
        (0.18, 0.35, C.HIGH_BARRIER_H),
        C.HIGH_BARRIER_POST,
        pos=(x + 0.85, y, C.HIGH_BARRIER_H * 0.5),
        name="high_post_r",
    )
    make_box(
        parent,
        (1.88, 0.4, panel_h),
        C.HIGH_BARRIER,
        pos=(x, y, C.HIGH_BARRIER_CLEARANCE + panel_h * 0.5),
        name="high_overhead",
    )
    make_box(
        parent,
        (1.9, 0.44, 0.14),
        (0.95, 0.82, 0.18, 1.0),
        pos=(x, y, C.HIGH_BARRIER_CLEARANCE + 0.07),
        name="high_beam",
        texture=hazard,
    )
    # Cross brace
    make_box(
        parent,
        (1.7, 0.08, 0.08),
        C.HIGH_BARRIER_POST,
        pos=(x, y, C.HIGH_BARRIER_H - 0.08),
        name="high_brace",
    )


def spawn_ramp(
    parent: NodePath,
    x: float,
    y: float,
    *,
    steel: Texture,
    hazard: Texture,
) -> None:
    """Climbable ramp: metal wedge with chevrons leading onto a short car stub."""
    ramp_np = make_wedge(
        parent,
        length=C.ROW_LENGTH * 0.68,
        width=1.9,
        height=C.TRAIN_HEIGHT,
        color=C.RAMP,
        pos=(x, y - C.ROW_LENGTH * 0.14, 0.02),
        name="ramp",
    )
    ramp_np.setLightOff(1)
    for i, yy in enumerate((-1.20, -0.70, -0.20, 0.30)):
        make_box(
            parent,
            (1.45, 0.22, 0.07),
            (0.95, 0.78, 0.12, 1),
            pos=(x, y + yy, 0.38 + i * 0.52),
            name=f"ramp_deck_stripe_{i}",
            texture=hazard,
            hpr=(0, -32, 0),
        )
    # Side rails
    make_box(
        parent,
        (0.08, C.ROW_LENGTH * 0.66, 0.10),
        (0.85, 0.72, 0.12, 1),
        pos=(x - 0.92, y - C.ROW_LENGTH * 0.14, 1.15),
        name="ramp_rail_l",
        hpr=(0, -32, 0),
    )
    make_box(
        parent,
        (0.08, C.ROW_LENGTH * 0.66, 0.10),
        (0.85, 0.72, 0.12, 1),
        pos=(x + 0.92, y - C.ROW_LENGTH * 0.14, 1.15),
        name="ramp_rail_r",
        hpr=(0, -32, 0),
    )
    # Chevron cue
    make_box(
        parent,
        (0.7, 0.35, 0.04),
        (0.95, 0.82, 0.15, 1),
        pos=(x, y - 0.55, 0.85),
        name="ramp_chevron",
        texture=hazard,
        hpr=(0, -32, 0),
    )
    spawn_train_car(
        parent,
        x,
        y + C.ROW_LENGTH * 0.34,
        length=C.ROW_LENGTH * 0.28,
        steel=steel,
        is_cab=False,
        name="ramp_car",
    )


def spawn_train_car(
    parent: NodePath,
    x: float,
    y: float,
    *,
    length: float,
    steel: Texture,
    is_cab: bool,
    name: str = "train",
) -> NodePath:
    """Detailed metro car. ``is_cab`` adds windshield, headlights, destination board."""
    holder = parent.attachNewNode(name)
    h = C.TRAIN_HEIGHT
    body_h = h * 0.78
    body_z = 0.28 + body_h * 0.5

    b = MeshBuilder(name + "_body")
    # Undercarriage
    b.add_box(1.72, length * 0.96, 0.22, (0.12, 0.12, 0.13, 1), pos=(0, 0, 0.18))
    # Main shell
    b.add_box(1.88, length * 0.98, body_h, C.TRAIN_BODY, pos=(0, 0, body_z))
    # Orange waist stripe
    b.add_box(1.92, length * 0.99, 0.10, C.TRAIN_STRIPE, pos=(0, 0, body_z - 0.18))
    # Roof
    b.add_box(1.70, length * 0.94, 0.12, C.TRAIN_ROOF, pos=(0, 0, h - 0.04))
    # HVAC units
    b.add_box(0.55, 0.70, 0.22, (0.40, 0.42, 0.45, 1), pos=(-0.35, -length * 0.18, h + 0.10))
    b.add_box(0.55, 0.70, 0.22, (0.40, 0.42, 0.45, 1), pos=(0.35, length * 0.16, h + 0.10))
    # Roof ribs
    for i in range(-2, 3):
        b.add_box(1.62, 0.05, 0.04, (0.48, 0.50, 0.54, 1), pos=(0, i * length * 0.16, h + 0.03))
    # Side windows and doors
    n_win = max(2, int(length / 0.85))
    for i in range(n_win):
        wy = -length * 0.38 + (i + 0.5) * (length * 0.76 / n_win)
        for sx in (-1, 1):
            b.add_box(0.04, 0.48, 0.42, C.TRAIN_GLASS, pos=(sx * 0.95, wy, body_z + 0.18))
    # Doors
    for sx in (-1, 1):
        b.add_box(0.05, 0.55, 0.95, (0.08, 0.18, 0.28, 1), pos=(sx * 0.95, 0.0, 0.28 + 0.55))
        b.add_box(0.02, 0.02, 0.85, (0.7, 0.72, 0.75, 1), pos=(sx * 0.98, 0.0, 0.28 + 0.55))
    # Bogies / wheels
    for wy in (-length * 0.32, length * 0.32):
        b.add_box(1.55, 0.55, 0.12, (0.15, 0.15, 0.16, 1), pos=(0, wy, 0.16))
        for sx in (-0.72, 0.72):
            b.add_cylinder(0.16, 0.10, (0.08, 0.08, 0.09, 1), pos=(sx, wy - 0.16, 0.16), hpr=(0, 0, 90), segments=10)
            b.add_cylinder(0.16, 0.10, (0.08, 0.08, 0.09, 1), pos=(sx, wy + 0.16, 0.16), hpr=(0, 0, 90), segments=10)

    if is_cab:
        # Front is -Y (toward the approaching runner / camera).
        b.add_box(1.70, 0.10, 0.70, (0.12, 0.22, 0.32, 0.85), pos=(0, -length * 0.50, body_z + 0.22))
        b.add_box(1.40, 0.06, 0.18, (0.05, 0.06, 0.08, 1), pos=(0, -length * 0.52, h - 0.28))  # dest board
        b.add_box(1.10, 0.04, 0.10, (0.95, 0.55, 0.12, 1), pos=(0, -length * 0.54, h - 0.28))
        # Headlights
        b.add_cylinder(0.09, 0.06, (1.0, 0.95, 0.75, 1), pos=(-0.55, -length * 0.52, 0.55), hpr=(0, 90, 0), segments=10)
        b.add_cylinder(0.09, 0.06, (1.0, 0.95, 0.75, 1), pos=(0.55, -length * 0.52, 0.55), hpr=(0, 90, 0), segments=10)
        b.add_box(1.88, 0.08, 0.18, C.TRAIN_ACCENT, pos=(0, -length * 0.50, 0.42))
    else:
        # Rear / coupling face
        b.add_box(1.70, 0.08, body_h * 0.9, (0.08, 0.20, 0.32, 1), pos=(0, -length * 0.50, body_z))
        b.add_box(0.35, 0.18, 0.18, (0.2, 0.2, 0.22, 1), pos=(0, -length * 0.52, 0.45))

    mesh = b.attach(holder, name=name + "_mesh")
    mesh.setTwoSided(True)
    holder.setPos(x, y, 0)
    # Unlit glow cards for headlights so they read on software GL
    if is_cab:
        glow = MeshBuilder("headlight_glow")
        glow.add_sphere(0.11, (1.0, 0.95, 0.7, 0.85), pos=(-0.55, -length * 0.55, 0.55), stacks=5, slices=8)
        glow.add_sphere(0.11, (1.0, 0.95, 0.7, 0.85), pos=(0.55, -length * 0.55, 0.55), stacks=5, slices=8)
        gnp = glow.attach(holder, name="headlights", transparent=True, unlit=True)
        gnp.setLightOff(1)
    return holder
