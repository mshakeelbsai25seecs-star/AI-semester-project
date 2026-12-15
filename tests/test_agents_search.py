"""Lookahead and Expectimax agents."""

from agents import ExpectimaxAgent, LookaheadAgent, create_agent
from game.actions import Action
from game.config import GameConfig
from game.core import GameCore
from tests.helpers import empty_row, make_core_with_track, pad_rows, row


def test_lookahead_jumps_imminent_low_barrier():
    cfg = GameConfig(observation_k=4)
    # Side lanes blocked by trains → only JUMP clears the mid low barrier.
    track = pad_rows(
        [row("train", "low_barrier", "train"), empty_row(), empty_row()]
    )
    core = make_core_with_track(track, config=cfg)
    agent = LookaheadAgent(cfg)
    action = agent.act(core.observe())
    assert action is Action.JUMP
    assert agent.nodes_expanded > 0


def test_lookahead_avoids_train_front():
    cfg = GameConfig(observation_k=4)
    track = pad_rows([row("empty", "train", "empty"), empty_row()])
    core = make_core_with_track(track, config=cfg)
    action = LookaheadAgent(cfg).act(core.observe())
    assert action in (Action.LEFT, Action.RIGHT)


def test_lookahead_survives_visible_window():
    cfg = GameConfig(observation_k=5, jump_duration=1, roll_duration=1)
    track = pad_rows(
        [
            row("empty", "low_barrier", "empty"),
            row("empty", "high_barrier", "empty"),
            row("train", "empty", "empty"),
            empty_row(),
            empty_row(),
        ]
    )
    core = make_core_with_track(track, config=cfg)
    agent = LookaheadAgent(cfg)
    obs = core.observe()
    for _ in range(5):
        if core.is_terminal:
            break
        obs, _, _, _ = core.step(agent.act(obs))
    assert not core.state.crashed


def test_lookahead_exposes_plan_metrics():
    cfg = GameConfig(observation_k=3)
    core = make_core_with_track(pad_rows([empty_row(), empty_row(), empty_row()]), config=cfg)
    agent = LookaheadAgent(cfg)
    agent.act(core.observe())
    assert isinstance(agent.last_plan, list)
    assert agent.nodes_expanded >= 1


def test_expectimax_returns_valid_action():
    cfg = GameConfig(observation_k=3)
    core = GameCore(cfg)
    obs = core.reset(7)
    agent = ExpectimaxAgent(cfg, extra_depth=1, chance_outcomes=8)
    action = agent.act(obs)
    assert isinstance(action, Action)
    assert agent.nodes_expanded > 0


def test_expectimax_prefers_safe_over_crash():
    cfg = GameConfig(observation_k=2)
    track = pad_rows([row("empty", "train", "empty"), empty_row()])
    core = make_core_with_track(track, config=cfg)
    agent = ExpectimaxAgent(cfg, extra_depth=0, chance_outcomes=6)
    action = agent.act(core.observe())
    assert action in (Action.LEFT, Action.RIGHT, Action.STAY)
    # STAY would crash; search should dodge when a free lane exists.
    assert action != Action.STAY


def test_create_search_agents_via_registry():
    cfg = GameConfig(observation_k=2)
    la = create_agent("lookahead", config=cfg)
    ex = create_agent("expectimax", config=cfg, extra_depth=1, chance_outcomes=6)
    core = GameCore(cfg)
    obs = core.reset(1)
    assert isinstance(la.act(obs), Action)
    assert isinstance(ex.act(obs), Action)


def test_lookahead_exposes_spatial_cost_and_crash_fallback_value():
    cfg = GameConfig(observation_k=2)
    track = pad_rows([row("train", "train", "train"), empty_row()])
    core = make_core_with_track(track, config=cfg)
    agent = LookaheadAgent(cfg)
    action = agent.act(core.observe())
    assert isinstance(action, Action)
    assert agent.last_value == cfg.crash_penalty
    assert agent.max_frontier_size >= 1
    assert agent.last_visited_size >= 1


def test_lookahead_stops_early_on_first_optimal_goal():
    cfg = GameConfig(observation_k=6)
    core = make_core_with_track(
        pad_rows([empty_row() for _ in range(8)]), config=cfg
    )
    agent = LookaheadAgent(cfg)
    agent.act(core.observe())
    assert agent.nodes_expanded <= 200


def test_expectimax_fast_at_full_k_and_extra_depth():
    import time

    cfg = GameConfig(observation_k=8)
    core = GameCore(cfg)
    obs = core.reset(42)
    agent = ExpectimaxAgent(cfg, extra_depth=2, chance_outcomes=16)
    t0 = time.perf_counter()
    action = agent.act(obs)
    elapsed = time.perf_counter() - t0
    assert isinstance(action, Action)
    assert elapsed < 1.0
    assert agent.max_frontier_size >= 1


def test_expectimax_eval_coin_weight_affects_leaf_value():
    cfg = GameConfig(observation_k=4)
    track = pad_rows([empty_row() for _ in range(6)])
    core = make_core_with_track(track, config=cfg)
    obs = core.observe()
    low_w = ExpectimaxAgent(cfg, extra_depth=1, chance_outcomes=8, eval_coin_weight=0.0)
    high_w = ExpectimaxAgent(cfg, extra_depth=1, chance_outcomes=8, eval_coin_weight=2.0)
    low_w.act(obs)
    high_w.act(obs)
    assert high_w.last_value > low_w.last_value


def test_iter_row_distribution_picks_highest_probability_outcomes():
    from agents.generator_model import iter_row_distribution
    from game.cells import CellType

    cfg = GameConfig(num_lanes=3)
    dist = iter_row_distribution(cfg, max_outcomes=1)
    assert len(dist) == 1
    prob, row_cells = dist[0]
    assert prob == 1.0
    assert all(c.type is CellType.EMPTY for c in row_cells)
