"""Reduced-state MDP agent solved with value iteration."""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from game.actions import Action, BodyStatus
from game.agent import Observation
from game.cells import Cell, CellType
from game.config import GameConfig
from game.core import GameCore

from agents.generator_model import CELL_KINDS, iter_row_distribution


# Reduced-state features (documented for the report / viewer):
#   1. lane            — discrete 0 .. num_lanes-1
#   2. body_status     — ground | jumping | rolling | on_train
#   3. near_rows       — cell-type pattern of the nearest ``horizon_rows``
#                        rows (default 1). Timers are folded into body_status
#                        (accurate when jump/roll duration == 1).
# Value iteration solves this finite MDP offline; act() is a table lookup.


CellCode = int
RowCode = Tuple[CellCode, ...]
NearCode = Tuple[RowCode, ...]
StateKey = Tuple[int, str, NearCode]  # lane, body, near row codes


_CELL_TO_CODE = {kind: i for i, kind in enumerate(CELL_KINDS)}
_CODE_TO_CELL = {i: kind for kind, i in _CELL_TO_CODE.items()}


def encode_cell(cell: Cell) -> CellCode:
    return _CELL_TO_CODE.get(cell.type, 0)


def decode_cell(code: CellCode) -> Cell:
    return Cell(_CODE_TO_CELL.get(code, CellType.EMPTY))


def encode_row(row: Sequence[Cell]) -> RowCode:
    return tuple(encode_cell(c) for c in row)


def decode_row(code: RowCode) -> Tuple[Cell, ...]:
    return tuple(decode_cell(c) for c in code)


def encode_state(
    lane: int,
    body: BodyStatus,
    rows: Sequence[Sequence[Cell]],
    horizon_rows: int,
) -> StateKey:
    near = tuple(encode_row(rows[i]) for i in range(min(horizon_rows, len(rows))))
    # Pad with empty rows if observation shorter than horizon (should be rare).
    while len(near) < horizon_rows:
        n = len(rows[0]) if rows else 3
        near = near + (tuple(0 for _ in range(n)),)
    return (lane, body.value, near)


@dataclass
class MdpSolveStats:
    states: int = 0
    iterations: int = 0
    policy_size: int = 0
    residual: float = 0.0
    solve_time_s: float = 0.0
    bellman_backups: int = 0


class MdpAgent:
    """Offline value iteration on a reduced MDP; fast policy lookup at play time.

    State features
    --------------
    - ``lane``
    - ``body_status``
    - cell-type pattern of the nearest ``horizon_rows`` (default 1)

    Transitions use ``GameCore`` for the deterministic effect of an action on
    the known near rows, then the generator probability model for the new row
    that slides into the window.
    """

    name = "mdp"

    def __init__(
        self,
        config: Optional[GameConfig] = None,
        *,
        horizon_rows: int = 1,
        gamma: float = 0.95,
        theta: float = 1e-3,
        max_iterations: int = 200,
        chance_outcomes: int = 48,
        seed: int = 0,
        auto_solve: bool = True,
    ) -> None:
        self.config = config or GameConfig()
        self.horizon_rows = max(1, horizon_rows)
        self.gamma = gamma
        self.theta = theta
        self.max_iterations = max_iterations
        self.chance_outcomes = chance_outcomes
        self.seed = seed
        self.values: Dict[StateKey, float] = {}
        self.policy: Dict[StateKey, Action] = {}
        self.stats = MdpSolveStats()
        self._row_dist = iter_row_distribution(
            self.config, max_outcomes=self.chance_outcomes
        )
        self._row_dist_encoded: List[Tuple[float, RowCode]] = [
            (prob, encode_row(row)) for prob, row in self._row_dist
        ]
        self._all_near: List[NearCode] = []
        # Cache deterministic step outcomes by (lane, body, target_cell_code, action)
        # since GameCore only inspects the target lane's cell in row 0.
        self._det_cache: Dict[
            Tuple[int, str, CellCode, Action], Tuple[float, bool, int, BodyStatus]
        ] = {}
        self._trans_cache: Dict[
            Tuple[StateKey, Action], List[Tuple[float, float, StateKey, bool]]
        ] = {}
        if auto_solve:
            self.solve()

    def reset(self) -> None:
        # Policy is episode-independent; nothing to clear.
        return None

    # ---------------------------------------------------------------- solve

    def solve(self) -> MdpSolveStats:
        """Run value iteration and rebuild the greedy policy."""
        t0 = time.perf_counter()
        self._trans_cache.clear()
        self._all_near = list(self._enumerate_near_patterns())
        states = list(self._enumerate_states())
        state_to_idx: Dict[StateKey, int] = {s: i for i, s in enumerate(states)}
        n_states = len(states)
        values = [0.0] * n_states

        actions = tuple(Action)
        residual = 0.0
        it = 0
        backups = 0
        gamma = self.gamma
        if self.horizon_rows == 1:
            # Fast synchronous Bellman sweeps: next-state distribution depends only on (new_lane, new_body).
            n_lanes = self.config.num_lanes
            body_vals = [b.value for b in BodyStatus]
            row_dist_idx: List[Tuple[float, RowCode]] = self._row_dist_encoded
            det_outcomes: List[List[Tuple[float, bool, int, str]]] = []
            for state in states:
                lane, body, near = state
                row_a: List[Tuple[float, bool, int, str]] = []
                for action in actions:
                    reward, done, nl, nb = self._deterministic_step(state, action)
                    row_a.append((reward, done, nl, nb.value))
                det_outcomes.append(row_a)

            for it in range(1, self.max_iterations + 1):
                exp_table: Dict[Tuple[int, str], float] = {}
                for nl in range(n_lanes):
                    for nb_val in body_vals:
                        ev = 0.0
                        for prob, rc in row_dist_idx:
                            ev += prob * values[state_to_idx[(nl, nb_val, (rc,))]]
                        exp_table[(nl, nb_val)] = ev

                new_values = [0.0] * n_states
                residual = 0.0
                for s_idx in range(n_states):
                    old = values[s_idx]
                    best = float("-inf")
                    for reward, done, nl, nb_val in det_outcomes[s_idx]:
                        backups += 1
                        q = reward if done else reward + gamma * exp_table[(nl, nb_val)]
                        if q > best:
                            best = q
                    new_values[s_idx] = best
                    diff = abs(old - best)
                    if diff > residual:
                        residual = diff
                values = new_values
                if residual < self.theta:
                    break

            final_exp: Dict[Tuple[int, str], float] = {}
            for nl in range(n_lanes):
                for nb_val in body_vals:
                    ev = 0.0
                    for prob, rc in row_dist_idx:
                        ev += prob * values[state_to_idx[(nl, nb_val, (rc,))]]
                    final_exp[(nl, nb_val)] = ev

            self.values = {states[i]: values[i] for i in range(n_states)}
            self.policy = {}
            for s_idx, state in enumerate(states):
                best_a = Action.STAY
                best_q = float("-inf")
                for a_idx, action in enumerate(actions):
                    reward, done, nl, nb_val = det_outcomes[s_idx][a_idx]
                    q = reward if done else reward + gamma * final_exp[(nl, nb_val)]
                    if q > best_q:
                        best_q = q
                        best_a = action
                self.policy[state] = best_a
        else:
            # General precomputed transition table for horizon_rows >= 2.
            pre_trans: List[List[Tuple[float, bool, List[Tuple[float, int]]]]] = []
            for state in states:
                row_actions: List[Tuple[float, bool, List[Tuple[float, int]]]] = []
                for action in actions:
                    trans = self._transitions(state, action)
                    reward = trans[0][1]
                    done = trans[0][3]
                    if done:
                        row_actions.append((reward, True, []))
                    else:
                        row_actions.append(
                            (
                                reward,
                                False,
                                [(prob, state_to_idx[nxt]) for prob, _, nxt, _ in trans],
                            )
                        )
                pre_trans.append(row_actions)

            for it in range(1, self.max_iterations + 1):
                residual = 0.0
                for s_idx in range(n_states):
                    old = values[s_idx]
                    best = float("-inf")
                    for reward, done, targets in pre_trans[s_idx]:
                        backups += 1
                        if done:
                            q = reward
                        else:
                            exp_v = 0.0
                            for prob, nxt_idx in targets:
                                exp_v += prob * values[nxt_idx]
                            q = reward + gamma * exp_v
                        if q > best:
                            best = q
                    values[s_idx] = best
                    diff = abs(old - best)
                    if diff > residual:
                        residual = diff
                if residual < self.theta:
                    break

            self.values = {states[i]: values[i] for i in range(n_states)}
            self.policy = {}
            for s_idx, state in enumerate(states):
                best_a = Action.STAY
                best_q = float("-inf")
                for a_idx, action in enumerate(actions):
                    reward, done, targets = pre_trans[s_idx][a_idx]
                    if done:
                        q = reward
                    else:
                        exp_v = 0.0
                        for prob, nxt_idx in targets:
                            exp_v += prob * values[nxt_idx]
                        q = reward + gamma * exp_v
                    if q > best_q:
                        best_q = q
                        best_a = action
                self.policy[state] = best_a

        self.stats = MdpSolveStats(
            states=len(states),
            iterations=it,
            policy_size=len(self.policy),
            residual=residual,
            solve_time_s=time.perf_counter() - t0,
            bellman_backups=backups,
        )
        return self.stats

    def _enumerate_near_patterns(self) -> Iterable[NearCode]:
        n = self.config.num_lanes
        codes = list(range(len(CELL_KINDS)))
        single_rows = list(itertools.product(codes, repeat=n))
        if self.horizon_rows == 1:
            for row in single_rows:
                yield (row,)
            return
        # horizon >= 2: full product can explode; cap via chance distribution rows.
        # Build from the approximate row bag for tractability.
        bag_rows = [encode_row(r) for _, r in self._row_dist]
        if not bag_rows:
            bag_rows = [tuple(0 for _ in range(n))]
        for combo in itertools.product(bag_rows, repeat=self.horizon_rows):
            yield combo

    def _enumerate_states(self) -> Iterable[StateKey]:
        bodies = [b.value for b in BodyStatus]
        for lane in range(self.config.num_lanes):
            for body in bodies:
                for near in self._all_near:
                    yield (lane, body, near)

    def _q_value(self, state: StateKey, action: Action) -> float:
        total = 0.0
        for prob, reward, nxt, terminal in self._transitions(state, action):
            if terminal:
                total += prob * reward
            else:
                total += prob * (reward + self.gamma * self.values.get(nxt, 0.0))
        return total

    def _deterministic_step(
        self, state: StateKey, action: Action
    ) -> Tuple[float, bool, int, BodyStatus]:
        lane, body, near = state
        if action is Action.LEFT:
            target_lane = max(0, lane - 1)
        elif action is Action.RIGHT:
            target_lane = min(self.config.num_lanes - 1, lane + 1)
        else:
            target_lane = lane
        cell_code = near[0][target_lane]
        cache_key = (lane, body, cell_code, action)
        cached = self._det_cache.get(cache_key)
        if cached is not None:
            return cached
        row0 = decode_row(near[0])
        obs = Observation(
            lane=lane,
            body_status=BodyStatus(body),
            jump_timer=1 if body == BodyStatus.JUMPING.value else 0,
            roll_timer=1 if body == BodyStatus.ROLLING.value else 0,
            speed=self.config.initial_speed,
            distance=0,
            coins=0,
            score=0.0,
            steps=0,
            rows=(row0,),
            train_climbing_enabled=self.config.train_climbing_enabled,
            num_lanes=self.config.num_lanes,
        )
        core = GameCore.from_observation(obs, self.config)
        _, reward, done, _ = core.step(action)
        result = (reward, done, core.state.lane, core.state.body_status)
        self._det_cache[cache_key] = result
        return result

    def _transitions(
        self, state: StateKey, action: Action
    ) -> List[Tuple[float, float, StateKey, bool]]:
        cached = self._trans_cache.get((state, action))
        if cached is not None:
            return cached

        reward, done, new_lane, new_body = self._deterministic_step(state, action)
        if done:
            out = [(1.0, reward, state, True)]
            self._trans_cache[(state, action)] = out
            return out

        _, _, near = state
        remaining = near[1:]
        new_body_val = new_body.value
        out: List[Tuple[float, float, StateKey, bool]] = []
        for prob, new_row_code in self._row_dist_encoded:
            window = remaining + (new_row_code,)
            while len(window) < self.horizon_rows:
                window = window + (new_row_code,)
            window = window[: self.horizon_rows]
            nxt: StateKey = (new_lane, new_body_val, window)
            out.append((prob, reward, nxt, False))
        self._trans_cache[(state, action)] = out
        return out

    # ------------------------------------------------------------------ act

    def act(self, observation: Observation) -> Action:
        if observation.terminal or not observation.rows:
            return Action.STAY
        key = encode_state(
            observation.lane,
            observation.body_status,
            observation.rows,
            self.horizon_rows,
        )
        action = self.policy.get(key)
        if action is not None:
            return action
        # Unseen pattern (e.g. train-top coin encoding differences): reactive fallback.
        return self._reactive_fallback(observation)

    @staticmethod
    def _reactive_fallback(obs: Observation) -> Action:
        row0 = obs.rows[0]
        cell = row0[obs.lane]

        def _is_safe(c: Cell) -> bool:
            if c.type in (CellType.EMPTY, CellType.COIN):
                return True
            return c.type is CellType.TRAIN_RAMP and obs.train_climbing_enabled

        if obs.body_status is BodyStatus.ON_TRAIN:
            if cell.is_train:
                return Action.STAY
            if not _is_safe(cell):
                if obs.lane > 0 and _is_safe(row0[obs.lane - 1]):
                    return Action.LEFT
                if obs.lane < obs.num_lanes - 1 and _is_safe(row0[obs.lane + 1]):
                    return Action.RIGHT
            return Action.STAY

        if cell.type is CellType.LOW_BARRIER:
            return Action.JUMP
        if cell.type is CellType.HIGH_BARRIER:
            return Action.ROLL
        if cell.is_train and not (
            cell.type is CellType.TRAIN_RAMP and obs.train_climbing_enabled
        ):
            if obs.lane > 0 and _is_safe(row0[obs.lane - 1]):
                return Action.LEFT
            if obs.lane < obs.num_lanes - 1 and _is_safe(row0[obs.lane + 1]):
                return Action.RIGHT
        return Action.STAY

    @property
    def policy_size(self) -> int:
        return len(self.policy)
