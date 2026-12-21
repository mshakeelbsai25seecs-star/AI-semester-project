"""Procedural track / city / runner visuals driven only by GameCore state."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from panda3d.core import NodePath

from game.actions import BodyStatus
from game.cells import Cell, CellType
from game.core import GameCore
from viewer import constants as C
from viewer.character import RunnerAvatar
from viewer.environment import build_city_strip, build_sky, draw_track_row, setup_atmosphere
from viewer.fx import CollectedCoins, hop_height
from viewer.geometry import clamp, exp_damp, smoothstep
from viewer.props import (
    spawn_coin,
    spawn_high_barrier,
    spawn_low_barrier,
    spawn_ramp,
    spawn_train_car,
)
from viewer.pursuer import PursuerPack
from viewer.textures import TextureBank


def lane_x(lane: int, num_lanes: int = 3) -> float:
    mid = (num_lanes - 1) * 0.5
    return (lane - mid) * C.LANE_WIDTH


class GameScene:
    """Owns visual nodes. Reads core state; never applies game rules."""

    def __init__(self, root: NodePath, render: NodePath, loader) -> None:
        self.root = root
        self.render = render
        self.loader = loader
        self.world = root.attachNewNode("world")
        self.track_root = self.world.attachNewNode("track")
        self.city_root = self.world.attachNewNode("city")
        self.runner_np = self.world.attachNewNode("runner")
        self._cell_nodes: Dict[Tuple[int, int], NodePath] = {}
        self._coin_nodes: Dict[Tuple[int, int], NodePath] = {}
        self._coin_spin: List[NodePath] = []
        self.collected_coins = CollectedCoins()
        self._scroll_y = 0.0
        self._target_lane_x = 0.0
        self._runner_z = 0.0
        self._built_static = False
        self._last_distance = -1
        self._city_built_until = -1
        self._hop_elapsed = 0.0
        self._hop_duration = 0.0
        self._roll_elapsed = 0.0
        self._roll_duration = 0.0
        self._coin_pops: List[Tuple[NodePath, float]] = []
        self._crash_notified = False

        self.textures = TextureBank()
        setup_atmosphere(self.render)
        self.sky = build_sky(self.world, self.textures)
        self.avatar = RunnerAvatar(self.runner_np)
        self.pursuers = PursuerPack(self.world)
        self._build_static_city()

    def _build_static_city(self) -> None:
        if self._built_static:
            return
        self._built_static = True
        y0 = -C.VISIBLE_BEHIND * C.ROW_LENGTH - 8.0
        y1 = 80.0 * C.ROW_LENGTH
        build_city_strip(self.city_root, self.textures, y0, y1, seed=17)
        self._city_built_until = 80

    def reset_visuals(self) -> None:
        for np in list(self._cell_nodes.values()):
            np.removeNode()
        self._cell_nodes.clear()
        self._coin_nodes.clear()
        self._coin_spin.clear()
        self.collected_coins.reset()
        self._scroll_y = 0.0
        self._last_distance = -1
        self._hop_elapsed = 0.0
        self._hop_duration = 0.0
        self._roll_elapsed = 0.0
        self._roll_duration = 0.0
        self._runner_z = 0.0
        self._crash_notified = False
        self.track_root.setPos(0, 0, 0)
        self.city_root.setPos(0, 0, 0)
        self.pursuers.reset()
        for pop, _t in self._coin_pops:
            if not pop.isEmpty():
                pop.removeNode()
        self._coin_pops.clear()

    def mark_coin_collected(self, row: int, lane: int) -> None:
        """Hide the coin mesh immediately and skip it on later rebuilds."""
        key = (int(row), int(lane))
        self.collected_coins.mark(*key)
        coin = self._coin_nodes.pop(key, None)
        if coin is not None and not coin.isEmpty():
            # Brief collection flash at the coin's last pose.
            flash = coin.copyTo(self.world)
            flash.setPos(self.runner_np.getX(), 0.4, max(0.7, self._runner_z + 0.9))
            flash.setScale(1.15)
            self._coin_pops.append((flash, 0.0))
            coin.removeNode()
        self._coin_spin = [c for c in self._coin_spin if not c.isEmpty()]

    def trigger_hop(self, duration_sec: float = 0.38) -> None:
        """Start a visible hop (covers duration-1 jumps that end inside one step)."""
        self._hop_elapsed = 0.0
        self._hop_duration = max(0.05, float(duration_sec))
        self._roll_duration = 0.0

    def trigger_roll(self, duration_sec: float = 0.38) -> None:
        """Start a visible roll (covers duration-1 rolls that end inside one step)."""
        self._roll_elapsed = 0.0
        self._roll_duration = max(0.05, float(duration_sec))
        self._hop_duration = 0.0

    @property
    def hop_active(self) -> bool:
        return self._hop_duration > 0.0 and self._hop_elapsed < self._hop_duration

    @property
    def roll_active(self) -> bool:
        return self._roll_duration > 0.0 and self._roll_elapsed < self._roll_duration

    @property
    def hop_progress(self) -> Optional[float]:
        if not self.hop_active:
            return None
        return clamp(self._hop_elapsed / max(1e-6, self._hop_duration), 0.0, 1.0)

    @property
    def roll_progress(self) -> Optional[float]:
        if not self.roll_active:
            return None
        return clamp(self._roll_elapsed / max(1e-6, self._roll_duration), 0.0, 1.0)

    def sync_from_core(self, core: GameCore, dt: float, step_alpha: float) -> None:
        """Update visuals from authoritative core state."""
        st = core.state
        cfg = core.config
        target_scroll = st.distance * C.ROW_LENGTH
        self._scroll_y = target_scroll - (1.0 - smoothstep(step_alpha)) * C.ROW_LENGTH * min(
            1.0, st.distance
        )
        self.track_root.setY(-self._scroll_y)
        self.city_root.setY(-self._scroll_y)
        self.sky.setPos(0, 0, 0)

        self._rebuild_cells_if_needed(core)
        self._extend_city_if_needed(st.distance)

        self._target_lane_x = lane_x(st.lane, cfg.num_lanes)
        cur_x = self.runner_np.getX()
        new_x = exp_damp(cur_x, self._target_lane_x, 12.0, dt)
        self.runner_np.setX(new_x)
        lane_error = self._target_lane_x - new_x

        base_z = 0.0
        if st.body_status is BodyStatus.ON_TRAIN:
            base_z = C.TRAIN_TOP_Z
            self._roll_duration = 0.0
        elif st.body_status is BodyStatus.JUMPING:
            total = max(1, cfg.jump_duration)
            t = 1.0 - (st.jump_timer / total)
            base_z = hop_height(
                min(1.0, t + (1.0 - step_alpha) / total),
                peak=1.35,
            )
            self._roll_duration = 0.0
        elif st.body_status is BodyStatus.ROLLING:
            self._hop_duration = 0.0

        if self.hop_active:
            self._hop_elapsed += dt
            progress = min(1.0, self._hop_elapsed / self._hop_duration)
            base_z = max(base_z, hop_height(progress, peak=1.45))
            if progress >= 1.0:
                self._hop_duration = 0.0

        if self.roll_active:
            self._roll_elapsed += dt
            if self._roll_elapsed >= self._roll_duration:
                self._roll_duration = 0.0

        # Vertical follow uses exponential damping (frame-rate independent).
        self._runner_z = exp_damp(self._runner_z, base_z, 16.0, dt)
        self.runner_np.setZ(self._runner_z)
        self.runner_np.setScale(1.0, 1.0, 1.0)
        self.runner_np.setP(0.0)
        self.runner_np.setY(0.0)

        hop_p = self.hop_progress
        roll_p = self.roll_progress
        if st.body_status is BodyStatus.JUMPING and hop_p is None:
            hop_p = 0.5
        if st.body_status is BodyStatus.ROLLING and roll_p is None:
            roll_p = 0.5

        self.avatar.update(
            dt,
            speed=st.speed,
            lane_error=lane_error,
            body_status=st.body_status,
            hop_progress=hop_p,
            roll_progress=roll_p,
            crashed=st.crashed,
            on_train=st.body_status is BodyStatus.ON_TRAIN,
        )

        if st.crashed and not self._crash_notified:
            self.pursuers.notify_crash()
            self._crash_notified = True
        elif not st.crashed:
            self._crash_notified = False

        paused_like = False
        self.pursuers.update(
            dt,
            runner_x=new_x,
            speed=st.speed,
            crashed=st.crashed,
            paused=paused_like,
        )

        for coin in self._coin_spin:
            if not coin.isEmpty():
                coin.setH(coin.getH() + dt * 180.0)

        self._tick_coin_pops(dt)

    def _tick_coin_pops(self, dt: float) -> None:
        alive: List[Tuple[NodePath, float]] = []
        for np, t in self._coin_pops:
            t += dt
            if np.isEmpty() or t > 0.28:
                if not np.isEmpty():
                    np.removeNode()
                continue
            np.setScale(1.15 + t * 2.4)
            np.setZ(np.getZ() + dt * 1.8)
            np.setH(np.getH() + dt * 420.0)
            alive.append((np, t))
        self._coin_pops = alive

    def _extend_city_if_needed(self, distance: int) -> None:
        if distance + C.VISIBLE_AHEAD < self._city_built_until - 8:
            return
        y0 = self._city_built_until * C.ROW_LENGTH
        self._city_built_until += 40
        y1 = self._city_built_until * C.ROW_LENGTH
        build_city_strip(self.city_root, self.textures, y0, y1, seed=17 + self._city_built_until)

    def _rebuild_cells_if_needed(self, core: GameCore) -> None:
        st = core.state
        if st.distance == self._last_distance and self._cell_nodes:
            return
        self._last_distance = st.distance

        for np in list(self._cell_nodes.values()):
            np.removeNode()
        self._cell_nodes.clear()
        self._coin_nodes.clear()
        self._coin_spin.clear()

        start = max(0, st.distance - C.VISIBLE_BEHIND)
        end = st.distance + C.VISIBLE_AHEAD
        for row_i in range(start, end):
            row = core.generator.get_row(row_i)
            y = row_i * C.ROW_LENGTH + C.ROW_LENGTH * 0.5
            self._draw_lane_segment(row_i, y, core.config.num_lanes)
            prev_row = core.generator.get_row(row_i - 1) if row_i > 0 else None
            for lane, cell in enumerate(row):
                prev = prev_row[lane] if prev_row is not None else None
                self._spawn_cell(
                    row_i,
                    lane,
                    cell,
                    y,
                    num_lanes=core.config.num_lanes,
                    prev_cell=prev,
                )

    def _draw_lane_segment(self, row_i: int, y: float, num_lanes: int) -> None:
        key = (row_i, -1)
        seg = draw_track_row(
            self.track_root, row_i, y, num_lanes, self.textures, lane_x
        )
        self._cell_nodes[key] = seg

    def _spawn_cell(
        self,
        row_i: int,
        lane: int,
        cell: Cell,
        y: float,
        *,
        num_lanes: int = 3,
        prev_cell: Optional[Cell] = None,
    ) -> None:
        x = lane_x(lane, num_lanes)
        key = (row_i, lane)
        holder = self.track_root.attachNewNode(f"cell_{row_i}_{lane}")
        self._cell_nodes[key] = holder
        show_coin = self.collected_coins.should_draw_coin(row_i, lane, cell)

        if cell.type is CellType.EMPTY:
            return

        if cell.type is CellType.COIN:
            if show_coin:
                self._add_coin(holder, row_i, lane, x, y, 0.85)
            return

        if cell.has_coin and not cell.is_train and show_coin:
            self._add_coin(holder, row_i, lane, x, y, 0.85)

        if cell.type is CellType.LOW_BARRIER:
            spawn_low_barrier(holder, x, y, self.textures.hazard)
            return

        if cell.type is CellType.HIGH_BARRIER:
            spawn_high_barrier(holder, x, y, self.textures.hazard)
            return

        if cell.type is CellType.TRAIN_RAMP:
            spawn_ramp(holder, x, y, steel=self.textures.steel, hazard=self.textures.hazard)
            if show_coin:
                self._add_coin(holder, row_i, lane, x, y, C.TRAIN_TOP_Z + 0.55)
            return

        if cell.type is CellType.TRAIN:
            is_cab = prev_cell is None or not prev_cell.is_train
            spawn_train_car(
                holder,
                x,
                y,
                length=C.ROW_LENGTH * 0.94,
                steel=self.textures.steel,
                is_cab=is_cab,
                name="train",
            )
            if show_coin:
                self._add_coin(holder, row_i, lane, x, y, C.TRAIN_TOP_Z + 0.55)

    def _add_coin(
        self,
        parent: NodePath,
        row_i: int,
        lane: int,
        x: float,
        y: float,
        z: float,
    ) -> None:
        coin = spawn_coin(parent, x, y, z, self.textures.steel)
        self._coin_nodes[(row_i, lane)] = coin
        self._coin_spin.append(coin)
