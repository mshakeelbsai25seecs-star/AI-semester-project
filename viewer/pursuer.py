"""Visual-only chasing dog and railway inspector. Never affects game rules."""

from __future__ import annotations

import math

from panda3d.core import NodePath

from viewer import constants as C
from viewer.geometry import MeshBuilder, clamp, exp_damp


class PursuerPack:
    """Dog (and inspector) follow the runner with lag and crash surges."""

    def __init__(self, world: NodePath) -> None:
        self.root = world.attachNewNode("pursuers")
        self.dog = self._build_dog(self.root)
        self.guard = self._build_guard(self.root)
        self._dog_x = 0.0
        self._guard_x = -1.6
        self._surge = 0.0
        self._phase = 0.0
        self._gap = 2.55
        self.reset()

    def reset(self) -> None:
        self._dog_x = 0.0
        self._guard_x = -1.6
        self._surge = 0.0
        self._phase = 0.0
        self._gap = 2.55
        self.dog.setPos(0, -2.6, 0)
        self.dog.setScale(1.35)
        self.guard.setPos(-1.8, -3.4, 0)
        self.guard.setScale(1.12)

    def notify_crash(self) -> None:
        self._surge = 1.0

    def notify_close_call(self) -> None:
        self._surge = max(self._surge, 0.55)

    def update(
        self,
        dt: float,
        *,
        runner_x: float,
        speed: float,
        crashed: bool,
        paused: bool,
    ) -> None:
        if crashed:
            self._surge = 1.0
        self._surge = max(0.0, self._surge - dt * (0.35 if crashed else 0.8))

        target_gap = 1.35 if crashed else (2.15 + 0.55 * (1.0 - self._surge))
        self._gap = exp_damp(self._gap, target_gap, 3.2 if crashed else 2.0, dt)

        self._dog_x = exp_damp(self._dog_x, runner_x, 6.5, dt)
        self._guard_x = exp_damp(self._guard_x, runner_x - 1.55, 4.0, dt)

        if not paused:
            self._phase += dt * (9.0 + speed * 2.8)

        bob = abs(math.sin(self._phase)) * 0.04
        self.dog.setPos(self._dog_x, -self._gap, bob)
        self.dog.setHpr(0, 0, clamp((runner_x - self._dog_x) * -12.0, -18.0, 18.0))
        self._animate_dog(self._phase, surge=self._surge)

        gbob = abs(math.sin(self._phase * 0.92 + 0.6)) * 0.035
        self.guard.setPos(self._guard_x, -self._gap - 0.85, gbob)
        self._animate_guard(self._phase * 0.92)

    def _animate_dog(self, phase: float, surge: float) -> None:
        swing = math.sin(phase)
        opp = math.sin(phase + math.pi)
        gallop = 28.0 + surge * 10.0
        self.dog.find("**/dog_spine").setHpr(0, -6.0 - surge * 8.0, 0)
        self.dog.find("**/dog_head").setHpr(0, 8.0 + surge * 6.0, swing * 4.0)
        self.dog.find("**/dog_tail").setHpr(swing * 18.0, 25.0 + surge * 10.0, 0)
        self.dog.find("**/leg_fl").setHpr(0, swing * gallop, 0)
        self.dog.find("**/leg_fr").setHpr(0, opp * gallop, 0)
        self.dog.find("**/leg_bl").setHpr(0, opp * gallop * 0.9, 0)
        self.dog.find("**/leg_br").setHpr(0, swing * gallop * 0.9, 0)
        self.dog.find("**/knee_fl").setHpr(0, max(0.0, -swing) * 35.0, 0)
        self.dog.find("**/knee_fr").setHpr(0, max(0.0, -opp) * 35.0, 0)
        self.dog.find("**/knee_bl").setHpr(0, max(0.0, swing) * 40.0, 0)
        self.dog.find("**/knee_br").setHpr(0, max(0.0, opp) * 40.0, 0)

    def _animate_guard(self, phase: float) -> None:
        swing = math.sin(phase)
        opp = math.sin(phase + math.pi)
        self.guard.find("**/g_arm_l").setHpr(0, opp * 32.0, 8)
        self.guard.find("**/g_arm_r").setHpr(0, swing * 32.0, -8)
        self.guard.find("**/g_leg_l").setHpr(0, swing * 28.0, 0)
        self.guard.find("**/g_leg_r").setHpr(0, opp * 28.0, 0)

    def _build_dog(self, parent: NodePath) -> NodePath:
        dog = parent.attachNewNode("dog")
        spine = dog.attachNewNode("dog_spine")
        spine.setZ(0.42)

        body = MeshBuilder("dog_body")
        body.add_sphere(0.20, C.DOG_FUR, scale=(0.85, 1.55, 0.78), stacks=7, slices=10)
        body.add_sphere(0.16, C.DOG_FUR, pos=(0, 0.28, 0.04), scale=(0.9, 1.0, 0.85), stacks=6, slices=8)
        body.add_box(0.22, 0.55, 0.08, C.DOG_DARK, pos=(0, 0.02, 0.12))  # saddle
        body.attach(spine, name="dog_body_mesh")

        head = spine.attachNewNode("dog_head")
        head.setPos(0, 0.42, 0.10)
        hm = MeshBuilder("dog_head_mesh")
        hm.add_sphere(0.13, C.DOG_FUR, scale=(0.95, 1.05, 0.9), stacks=6, slices=10)
        hm.add_sphere(0.07, C.DOG_DARK, pos=(0, 0.14, -0.03), scale=(0.8, 1.3, 0.7), stacks=5, slices=8)
        hm.add_sphere(0.018, (0.05, 0.05, 0.05, 1), pos=(-0.045, 0.10, 0.04), stacks=4, slices=6)
        hm.add_sphere(0.018, (0.05, 0.05, 0.05, 1), pos=(0.045, 0.10, 0.04), stacks=4, slices=6)
        hm.add_sphere(0.025, (0.08, 0.06, 0.05, 1), pos=(0, 0.22, -0.03), stacks=4, slices=6)
        # ears
        hm.add_box(0.05, 0.04, 0.12, C.DOG_DARK, pos=(-0.08, -0.02, 0.12), hpr=(0, 0, 18))
        hm.add_box(0.05, 0.04, 0.12, C.DOG_DARK, pos=(0.08, -0.02, 0.12), hpr=(0, 0, -18))
        hm.attach(head, name="dog_head_mesh")

        tail = spine.attachNewNode("dog_tail")
        tail.setPos(0, -0.32, 0.06)
        tm = MeshBuilder("dog_tail_mesh")
        tm.add_cylinder(0.035, 0.32, C.DOG_FUR, pos=(0, -0.12, 0.06), hpr=(0, -55, 0), segments=7, radius_top=0.015)
        tm.attach(tail, name="dog_tail_mesh")

        self._dog_leg(spine, "leg_fl", -0.10, 0.18)
        self._dog_leg(spine, "leg_fr", 0.10, 0.18)
        self._dog_leg(spine, "leg_bl", -0.10, -0.18)
        self._dog_leg(spine, "leg_br", 0.10, -0.18)
        return dog

    def _dog_leg(self, parent: NodePath, name: str, x: float, y: float) -> None:
        hip = parent.attachNewNode(name)
        hip.setPos(x, y, -0.08)
        upper = MeshBuilder(name + "_u")
        upper.add_cylinder(0.04, 0.20, C.DOG_FUR, pos=(0, 0, -0.10), segments=7)
        upper.attach(hip, name=name + "_upper")
        knee = hip.attachNewNode(name.replace("leg_", "knee_"))
        knee.setZ(-0.20)
        lower = MeshBuilder(name + "_l")
        lower.add_cylinder(0.032, 0.18, C.DOG_DARK, pos=(0, 0, -0.09), segments=7)
        lower.add_box(0.06, 0.09, 0.04, (0.08, 0.07, 0.06, 1), pos=(0, 0.02, -0.18))
        lower.attach(knee, name=name + "_lower")

    def _build_guard(self, parent: NodePath) -> NodePath:
        g = parent.attachNewNode("guard")
        torso = MeshBuilder("g_torso")
        torso.add_box(0.32, 0.20, 0.46, C.GUARD, pos=(0, 0, 1.12))
        torso.add_box(0.34, 0.22, 0.10, (0.85, 0.75, 0.15, 1), pos=(0, 0, 1.18))  # hi-vis band
        torso.add_sphere(0.12, C.SKIN, pos=(0, 0, 1.48), stacks=6, slices=10)
        torso.add_cylinder(0.13, 0.08, (0.12, 0.14, 0.22, 1), pos=(0, 0, 1.58), segments=10)  # cap
        torso.add_box(0.16, 0.12, 0.03, (0.12, 0.14, 0.22, 1), pos=(0, 0.10, 1.54))
        torso.attach(g, name="g_body")

        for name, x, swing_sign in (("g_arm_l", -0.20, 1), ("g_arm_r", 0.20, -1)):
            arm = g.attachNewNode(name)
            arm.setPos(x, 0, 1.28)
            m = MeshBuilder(name)
            m.add_cylinder(0.05, 0.42, C.GUARD, pos=(0, 0, -0.21), segments=7)
            m.add_sphere(0.045, C.SKIN, pos=(0, 0, -0.44), stacks=4, slices=6)
            m.attach(arm, name=name + "_mesh")

        for name, x in (("g_leg_l", -0.09), ("g_leg_r", 0.09)):
            leg = g.attachNewNode(name)
            leg.setPos(x, 0, 0.88)
            m = MeshBuilder(name)
            m.add_cylinder(0.06, 0.78, (0.12, 0.14, 0.20, 1), pos=(0, 0, -0.39), segments=7)
            m.add_box(0.10, 0.20, 0.07, C.SHOE, pos=(0, 0.04, -0.80))
            m.attach(leg, name=name + "_mesh")
        return g
