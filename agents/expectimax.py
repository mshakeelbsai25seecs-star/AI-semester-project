"""Expectimax agent with chance nodes beyond the visible window."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from game.actions import Action, BodyStatus
from game.agent import Observation
from game.cells import Cell, CellType
from game.config import GameConfig
from game.core import GameCore

from agents.generator_model import iter_row_distribution

Row = Tuple[Cell, ...]
_StepKey = Tuple[int, str, int, int, Row, Action]
_StepVal = Tuple[float, bool, int, BodyStatus, int, int]
_MemoKey = Tuple[int, str, int, int, int]


class ExpectimaxAgent:
    """Expectimax over visible rows, then chance nodes for unseen rows.

    - Max nodes: pick the action with the best expected value.
    - Chance nodes: average over approximate generator row outcomes.
    - At the depth limit, use a static evaluation of continuation coin
      expectation, remaining visible coins, and posture.

    Uses ``GameCore`` for every deterministic transition (cached by single-step
    state + row + action) and memoizes the search DAG over ``(lane, body,
    timers, distance, sampled_suffix)``.
    """

    name = "expectimax"

    def __init__(
        self,
        config: Optional[GameConfig] = None,
        *,
        extra_depth: int = 2,
        chance_outcomes: int = 24,
        eval_coin_weight: float = 0.5,
    ) -> None:
        self.config = config or GameConfig()
        self.extra_depth = max(0, extra_depth)
        self.chance_outcomes = max(1, chance_outcomes)
        self.eval_coin_weight = eval_coin_weight
        self.nodes_expanded: int = 0
        self.max_frontier_size: int = 0
        self.last_value: float = 0.0
        self._chance_rows: List[Tuple[float, Row]] = iter_row_distribution(
            self.config, max_outcomes=self.chance_outcomes
        )
        self._expected_row_coin_value: float = (
            sum(
                prob
                * sum(1.0 for c in row if c.type is CellType.COIN or c.has_coin)
                for prob, row in self._chance_rows
            )
            * self.config.coin_reward
        )
        self._step_cache: Dict[_StepKey, _StepVal] = {}

    def reset(self) -> None:
        self.nodes_expanded = 0
        self.max_frontier_size = 0
        self.last_value = 0.0

    def _step_transition(
        self,
        lane: int,
        body: BodyStatus,
        jump_timer: int,
        roll_timer: int,
        row: Row,
        action: Action,
    ) -> _StepVal:
        key: _StepKey = (lane, body.value, jump_timer, roll_timer, row, action)
        cached = self._step_cache.get(key)
        if cached is not None:
            return cached
        obs = Observation(
            lane=lane,
            body_status=body,
            jump_timer=jump_timer,
            roll_timer=roll_timer,
            speed=self.config.initial_speed,
            distance=0,
            coins=0,
            score=0.0,
            steps=0,
            rows=(row,),
            train_climbing_enabled=self.config.train_climbing_enabled,
            num_lanes=self.config.num_lanes,
        )
        core = GameCore.from_observation(obs, self.config)
        _, reward, done, _ = core.step(action)
        val: _StepVal = (
            reward,
            done,
            core.state.lane,
            core.state.body_status,
            core.state.jump_timer,
            core.state.roll_timer,
        )
        self._step_cache[key] = val
        return val

    def act(self, observation: Observation) -> Action:
        self.nodes_expanded = 0
        self.max_frontier_size = 0
        self.last_value = 0.0
        if observation.terminal or not observation.rows:
            return Action.STAY

        known_rows: Tuple[Row, ...] = tuple(observation.rows)
        known_len = len(known_rows)
        depth_limit = observation.k + self.extra_depth
        memo: Dict[_MemoKey, float] = {}

        best_action = Action.STAY
        best_value = float("-inf")
        first_row = known_rows[0]

        for action in Action:
            reward, done, nl, nb, njt, nrt = self._step_transition(
                observation.lane,
                observation.body_status,
                observation.jump_timer,
                observation.roll_timer,
                first_row,
                action,
            )
            self.nodes_expanded += 1
            if done:
                value = reward
            else:
                value = reward + self._expectimax_state(
                    nl, nb, njt, nrt, 1, known_rows, known_len, depth_limit, memo
                )
            if value > best_value:
                best_value = value
                best_action = action

        self.max_frontier_size = len(memo)
        self.last_value = best_value
        return best_action

    def _expectimax_state(
        self,
        lane: int,
        body: BodyStatus,
        jump_timer: int,
        roll_timer: int,
        distance: int,
        known_rows: Tuple[Row, ...],
        known_len: int,
        depth_limit: int,
        memo: Dict[_MemoKey, float],
    ) -> float:
        if distance >= depth_limit:
            return self._evaluate_state(body, distance, known_rows, known_len, depth_limit)

        key: _MemoKey = (lane, body.value, jump_timer, roll_timer, distance)
        cached = memo.get(key)
        if cached is not None:
            return cached

        if distance < known_len:
            val = self._max_value(
                lane,
                body,
                jump_timer,
                roll_timer,
                distance,
                known_rows[distance],
                known_rows,
                known_len,
                depth_limit,
                memo,
            )
        else:
            val = 0.0
            for prob, sampled_row in self._chance_rows:
                val += prob * self._max_value(
                    lane,
                    body,
                    jump_timer,
                    roll_timer,
                    distance,
                    sampled_row,
                    known_rows,
                    known_len,
                    depth_limit,
                    memo,
                )

        memo[key] = val
        return val

    def _max_value(
        self,
        lane: int,
        body: BodyStatus,
        jump_timer: int,
        roll_timer: int,
        distance: int,
        row: Row,
        known_rows: Tuple[Row, ...],
        known_len: int,
        depth_limit: int,
        memo: Dict[_MemoKey, float],
    ) -> float:
        best = float("-inf")
        next_dist = distance + 1
        for action in Action:
            reward, done, nl, nb, njt, nrt = self._step_transition(
                lane, body, jump_timer, roll_timer, row, action
            )
            self.nodes_expanded += 1
            if done:
                val = reward
            else:
                val = reward + self._expectimax_state(
                    nl,
                    nb,
                    njt,
                    nrt,
                    next_dist,
                    known_rows,
                    known_len,
                    depth_limit,
                    memo,
                )
            if val > best:
                best = val
        return best

    def _evaluate_state(
        self,
        body: BodyStatus,
        distance: int,
        known_rows: Tuple[Row, ...],
        known_len: int,
        depth_limit: int,
    ) -> float:
        """Leaf evaluation: continuation coin expectation + remaining visible coins + posture."""
        cfg = self.config
        value = cfg.step_reward * 0.5 + self.eval_coin_weight * self._expected_row_coin_value
        for offset in range(distance, min(known_len, depth_limit)):
            for cell in known_rows[offset]:
                if cell.type is CellType.COIN or cell.has_coin:
                    value += self.eval_coin_weight * cfg.coin_reward
        if body is BodyStatus.ON_TRAIN:
            value += 0.02
        elif body is BodyStatus.GROUND:
            value += 0.01
        return value
