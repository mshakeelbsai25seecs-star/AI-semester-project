"""Articulated human runner with a visual-only run / jump / roll cycle."""

from __future__ import annotations

import math
from typing import Optional

from panda3d.core import NodePath

from game.actions import BodyStatus
from viewer import constants as C
from viewer.geometry import MeshBuilder, clamp, exp_damp, lerp


def _part(parent: NodePath, name: str, builder: MeshBuilder) -> NodePath:
    return builder.attach(parent, name=name)


class RunnerAvatar:
    """Well-proportioned runner. Pose is visual only; core owns collisions."""

    def __init__(self, parent: NodePath) -> None:
        self.root = parent
        self.pose = parent.attachNewNode("pose")
        parent.setScale(1.18)
        self._phase = 0.0
        self._lean = 0.0
        self._land = 0.0
        self._was_airborne = False
        self._build()

    def _build(self) -> None:
        p = self.pose

        # Grounding shadow
        shadow = MeshBuilder("shadow")
        shadow.add_cylinder(0.38, 0.02, (0.02, 0.02, 0.03, 0.38), segments=14)
        sh = shadow.attach(p, name="shadow", transparent=True, unlit=True)
        sh.setZ(0.02)
        sh.setLightOff(1)
        self.shadow = sh

        self.pelvis = p.attachNewNode("pelvis")
        self.pelvis.setZ(0.92)

        hips = MeshBuilder("hips")
        hips.add_box(0.32, 0.20, 0.16, C.PANTS)
        _part(self.pelvis, "hips_mesh", hips)

        self.torso = self.pelvis.attachNewNode("torso")
        self.torso.setZ(0.10)
        torso = MeshBuilder("torso_mesh")
        torso.add_box(0.36, 0.22, 0.42, C.HOODIE, pos=(0, 0, 0.22))
        # hoodie hem / pocket
        torso.add_box(0.34, 0.23, 0.08, (0.14, 0.34, 0.52, 1.0), pos=(0, 0.0, 0.04))
        torso.add_box(0.16, 0.04, 0.12, (0.12, 0.30, 0.46, 1.0), pos=(0, 0.12, 0.16))
        _part(self.torso, "torso_mesh", torso)

        pack = MeshBuilder("pack")
        pack.add_box(0.28, 0.14, 0.34, C.PACK, pos=(0, -0.18, 0.24))
        pack.add_box(0.22, 0.04, 0.08, (0.85, 0.55, 0.12, 1.0), pos=(0, -0.26, 0.30))
        pack.add_cylinder(0.035, 0.28, (0.15, 0.15, 0.16, 1.0), pos=(-0.12, -0.10, 0.28), hpr=(0, 90, 0), segments=8)
        pack.add_cylinder(0.035, 0.28, (0.15, 0.15, 0.16, 1.0), pos=(0.12, -0.10, 0.28), hpr=(0, 90, 0), segments=8)
        _part(self.torso, "pack", pack)

        self.head = self.torso.attachNewNode("head")
        self.head.setZ(0.50)
        head = MeshBuilder("head_mesh")
        head.add_sphere(0.125, C.SKIN, scale=(1.0, 0.95, 1.08), stacks=8, slices=12)
        # neck
        head.add_cylinder(0.055, 0.08, C.SKIN, pos=(0, 0, -0.12), segments=8)
        _part(self.head, "head_mesh", head)

        hair = MeshBuilder("hair")
        hair.add_sphere(0.128, C.HAIR, pos=(0, -0.01, 0.03), scale=(1.02, 1.05, 0.72), stacks=6, slices=10)
        _part(self.head, "hair", hair)

        cap = MeshBuilder("cap")
        cap.add_sphere(0.132, C.CAP, pos=(0, 0.0, 0.05), scale=(1.05, 1.08, 0.55), stacks=6, slices=10)
        cap.add_box(0.16, 0.14, 0.025, C.CAP, pos=(0, 0.12, 0.02))
        _part(self.head, "cap", cap)

        # Arms
        self.arm_l = self._make_arm(self.torso, "arm_l", -1)
        self.arm_r = self._make_arm(self.torso, "arm_r", 1)
        # Legs
        self.leg_l = self._make_leg(self.pelvis, "leg_l", -1)
        self.leg_r = self._make_leg(self.pelvis, "leg_r", 1)

    def _make_arm(self, parent: NodePath, name: str, side: int) -> dict:
        shoulder = parent.attachNewNode(name)
        shoulder.setPos(side * 0.22, 0.0, 0.38)
        upper = MeshBuilder(name + "_u")
        upper.add_cylinder(0.055, 0.28, C.HOODIE, pos=(0, 0, -0.14), segments=8)
        upper.add_sphere(0.06, C.HOODIE, pos=(0, 0, 0.0), stacks=5, slices=8)
        _part(shoulder, name + "_upper", upper)
        elbow = shoulder.attachNewNode(name + "_elbow")
        elbow.setZ(-0.28)
        lower = MeshBuilder(name + "_l")
        lower.add_cylinder(0.045, 0.26, C.SKIN, pos=(0, 0, -0.13), segments=8)
        lower.add_sphere(0.05, C.SKIN, pos=(0, 0, -0.26), stacks=5, slices=8)
        _part(elbow, name + "_fore", lower)
        return {"shoulder": shoulder, "elbow": elbow}

    def _make_leg(self, parent: NodePath, name: str, side: int) -> dict:
        hip = parent.attachNewNode(name)
        hip.setPos(side * 0.10, 0.0, -0.04)
        thigh = MeshBuilder(name + "_t")
        thigh.add_cylinder(0.07, 0.38, C.PANTS, pos=(0, 0, -0.19), segments=8)
        thigh.add_sphere(0.075, C.PANTS, pos=(0, 0, 0.0), stacks=5, slices=8)
        _part(hip, name + "_thigh", thigh)
        knee = hip.attachNewNode(name + "_knee")
        knee.setZ(-0.38)
        shin = MeshBuilder(name + "_s")
        shin.add_cylinder(0.055, 0.36, C.PANTS, pos=(0, 0, -0.18), segments=8)
        _part(knee, name + "_shin", shin)
        ankle = knee.attachNewNode(name + "_ankle")
        ankle.setZ(-0.36)
        shoe = MeshBuilder(name + "_shoe")
        shoe.add_box(0.11, 0.24, 0.08, C.SHOE, pos=(0, 0.05, -0.02))
        shoe.add_box(0.11, 0.08, 0.05, (0.85, 0.85, 0.88, 1.0), pos=(0, 0.12, -0.04))
        _part(ankle, name + "_shoe", shoe)
        return {"hip": hip, "knee": knee, "ankle": ankle}

    def update(
        self,
        dt: float,
        *,
        speed: float,
        lane_error: float,
        body_status: BodyStatus,
        hop_progress: Optional[float],
        roll_progress: Optional[float],
        crashed: bool,
        on_train: bool,
    ) -> None:
        cadence = 7.2 + speed * 2.4
        running = (
            not crashed
            and hop_progress is None
            and roll_progress is None
            and body_status is not BodyStatus.JUMPING
            and body_status is not BodyStatus.ROLLING
        )
        if running:
            self._phase += dt * cadence
        else:
            self._phase += dt * cadence * 0.35

        target_lean = clamp(-lane_error * 18.0, -16.0, 16.0)
        self._lean = exp_damp(self._lean, target_lean, 10.0, dt)

        airborne = hop_progress is not None or body_status is BodyStatus.JUMPING
        if self._was_airborne and not airborne:
            self._land = 1.0
        self._was_airborne = airborne
        self._land = max(0.0, self._land - dt * 4.5)

        if crashed:
            self._apply_crash()
            return

        if roll_progress is not None or body_status is BodyStatus.ROLLING:
            t = 0.5 if roll_progress is None else roll_progress
            self._apply_roll(t)
            return

        if hop_progress is not None or body_status is BodyStatus.JUMPING:
            t = 0.5 if hop_progress is None else hop_progress
            self._apply_jump(t)
            return

        self._apply_run(on_train=on_train)

    def _apply_run(self, on_train: bool) -> None:
        ph = self._phase
        swing = math.sin(ph)
        swing_opp = math.sin(ph + math.pi)
        bounce = abs(math.sin(ph)) * 0.045
        land_dip = self._land * 0.08

        self.pose.setPos(0, 0, bounce - land_dip)
        self.pose.setHpr(0, 6.0 if on_train else 4.0, self._lean)
        self.pose.setScale(1, 1, 1)

        self.pelvis.setZ(0.92)
        self.torso.setHpr(swing * 4.0, 4.0, -self._lean * 0.25)
        self.head.setHpr(-swing * 3.0, -2.0, 0)

        self._set_arm(self.arm_l, swing_opp * 38.0, 18.0 + abs(swing_opp) * 12.0)
        self._set_arm(self.arm_r, swing * 38.0, 18.0 + abs(swing) * 12.0)
        self._set_leg(self.leg_l, swing * 32.0, 8.0 + max(0.0, -swing) * 42.0)
        self._set_leg(self.leg_r, swing_opp * 32.0, 8.0 + max(0.0, -swing_opp) * 42.0)
        self.shadow.setScale(1.0 + bounce * 1.5)

    def _apply_jump(self, t: float) -> None:
        t = clamp(t, 0.0, 1.0)
        tuck = math.sin(math.pi * t)
        self.pose.setPos(0, 0, 0)
        self.pose.setHpr(0, -8.0 * tuck, self._lean * 0.4)
        self.pose.setScale(1, 1, 1)
        self.pelvis.setZ(0.92)
        self.torso.setHpr(0, -10.0 * tuck, 0)
        self.head.setHpr(0, 8.0 * tuck, 0)
        self._set_arm(self.arm_l, -70.0 * tuck - 10.0, 25.0)
        self._set_arm(self.arm_r, -70.0 * tuck - 10.0, 25.0)
        self._set_leg(self.leg_l, 28.0 * tuck, 55.0 * tuck + 10.0)
        self._set_leg(self.leg_r, 18.0 * tuck, 48.0 * tuck + 10.0)
        self.shadow.setScale(max(0.45, 1.0 - tuck * 0.5))

    def _apply_roll(self, t: float) -> None:
        t = clamp(t, 0.0, 1.0)
        crouch = math.sin(math.pi * min(1.0, t * 1.15))
        # Keep a readable crouched silhouette; tests look at pose pitch / height.
        self.pose.setPos(0, 0.12 * crouch, -0.22 * crouch)
        self.pose.setHpr(0, 48.0 * crouch, self._lean * 0.2)
        self.pose.setScale(1.0, 1.0, lerp(1.0, 0.72, crouch))
        self.pelvis.setZ(0.78)
        self.torso.setHpr(0, 18.0 * crouch, 0)
        self.head.setHpr(0, 20.0 * crouch, 0)
        self._set_arm(self.arm_l, 40.0, 70.0)
        self._set_arm(self.arm_r, 40.0, 70.0)
        self._set_leg(self.leg_l, 50.0 * crouch, 80.0 * crouch)
        self._set_leg(self.leg_r, 50.0 * crouch, 80.0 * crouch)
        self.shadow.setScale(1.15)

    def _apply_crash(self) -> None:
        self.pose.setPos(0, -0.15, -0.25)
        self.pose.setHpr(18.0, 72.0, 22.0)
        self.pose.setScale(1, 1, 0.85)
        self.torso.setHpr(0, 10, 0)
        self._set_arm(self.arm_l, -20.0, 40.0)
        self._set_arm(self.arm_r, 50.0, 20.0)
        self._set_leg(self.leg_l, 20.0, 30.0)
        self._set_leg(self.leg_r, -10.0, 50.0)

    def _set_arm(self, arm: dict, swing: float, bend: float) -> None:
        arm["shoulder"].setHpr(0, swing, 8.0)
        arm["elbow"].setHpr(0, bend, 0)

    def _set_leg(self, leg: dict, swing: float, bend: float) -> None:
        leg["hip"].setHpr(0, swing, 0)
        leg["knee"].setHpr(0, -bend, 0)
        leg["ankle"].setHpr(0, bend * 0.25, 0)
