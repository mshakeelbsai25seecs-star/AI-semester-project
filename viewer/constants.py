"""Shared layout constants for the 3D scene (visual only)."""

LANE_WIDTH = 2.4
ROW_LENGTH = 4.0
TRACK_HALF_WIDTH = 4.2
VISIBLE_AHEAD = 28
VISIBLE_BEHIND = 4

# Body heights (visual)
RUNNER_HEIGHT = 1.6
TRAIN_HEIGHT = 2.4
TRAIN_TOP_Z = TRAIN_HEIGHT
LOW_BARRIER_H = 0.85
HIGH_BARRIER_H = 2.1
HIGH_BARRIER_CLEARANCE = 1.05

# Palette — bright subway / summer city, not purple-default AI look
SKY_TOP = (0.35, 0.62, 0.95, 1.0)
SKY_HORIZON = (0.85, 0.92, 1.0, 1.0)
GROUND = (0.22, 0.24, 0.28, 1.0)
RAIL = (0.95, 0.78, 0.18, 1.0)
LANE_PAINT = (0.92, 0.92, 0.95, 1.0)
COIN = (1.0, 0.82, 0.12, 1.0)
LOW_BARRIER = (0.95, 0.55, 0.08, 1.0)
HIGH_BARRIER = (0.55, 0.58, 0.65, 1.0)
HIGH_BARRIER_POST = (0.35, 0.38, 0.44, 1.0)
TRAIN_BODY = (0.15, 0.45, 0.85, 1.0)
TRAIN_ACCENT = (0.95, 0.35, 0.15, 1.0)
RAMP = (0.75, 0.78, 0.82, 1.0)
RUNNER = (0.95, 0.25, 0.35, 1.0)
BUILDING_COLORS = (
    (0.55, 0.62, 0.72, 1.0),
    (0.42, 0.48, 0.58, 1.0),
    (0.62, 0.55, 0.48, 1.0),
    (0.38, 0.52, 0.55, 1.0),
    (0.50, 0.45, 0.55, 1.0),
)
