"""Offscreen Panda3D smoke test (skips if display/GL unavailable)."""

from __future__ import annotations

import pytest


def test_viewer_offscreen_runs_briefly():
    # Allow CI / headless VMs without a usable GL context to skip cleanly.
    try:
        from viewer.app import ViewerApp
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"viewer import failed: {exc}")

    try:
        app = ViewerApp(window_type="offscreen")
    except Exception as exc:
        pytest.skip(f"offscreen window unavailable: {exc}")

    try:
        # Drive a handful of frames without entering the blocking run() loop.
        for _ in range(12):
            app.taskMgr.step()
        assert app.core.state.distance >= 0
        assert app.scene.runner_np is not None
        # Human + Random registry path used by the viewer panel.
        assert app.agent_name == "human"
    finally:
        try:
            app.taskMgr.remove("game_update")
        except Exception:
            pass
        try:
            app.destroy()
        except Exception:
            pass


def test_high_barrier_renders_as_overhead_archway_and_roll_animates():
    try:
        from game.cells import Cell, CellType
        from viewer import constants as C
        from viewer.app import ViewerApp
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"viewer import failed: {exc}")

    try:
        app = ViewerApp(window_type="offscreen")
    except Exception as exc:
        pytest.skip(f"offscreen window unavailable: {exc}")

    try:
        # 1. Verify HIGH_BARRIER spawns overhead panel above clearance + two side posts
        row_with_high = (
            Cell(CellType.EMPTY),
            Cell(CellType.HIGH_BARRIER),
            Cell(CellType.EMPTY),
        )
        app.core.load_scripted_track([row_with_high], seed=1)
        app.scene.reset_visuals()
        app.scene.sync_from_core(app.core, dt=0.016, step_alpha=1.0)

        holder = app.scene._cell_nodes[(0, 1)]
        post_l = holder.find("**/high_post_l")
        post_r = holder.find("**/high_post_r")
        overhead = holder.find("**/high_overhead")
        assert not post_l.isEmpty()
        assert not post_r.isEmpty()
        assert not overhead.isEmpty()
        min_pt, max_pt = overhead.getTightBounds()
        assert min_pt.getZ() >= C.HIGH_BARRIER_CLEARANCE - 0.05
        assert max_pt.getZ() <= C.HIGH_BARRIER_H + 0.05

        # 2. Verify timed roll keeps a crouched pose for duration-1 rolls
        assert not app.scene.roll_active
        app.scene.trigger_roll(duration_sec=0.38)
        assert app.scene.roll_active
        app.scene.sync_from_core(app.core, dt=0.20, step_alpha=0.5)
        pose = app.scene.runner_np.find("**/pose")
        assert not pose.isEmpty()
        assert pose.getZ() < -0.15
        assert pose.getP() > 25.0
        dog = app.scene.pursuers.dog
        assert not dog.isEmpty()
        assert not dog.find("**/dog_head").isEmpty()
    finally:
        try:
            app.taskMgr.remove("game_update")
        except Exception:
            pass
        try:
            app.destroy()
        except Exception:
            pass


def test_viewer_waits_for_start_on_launch_and_restart():
    try:
        from viewer.app import ViewerApp
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"viewer import failed: {exc}")

    try:
        app = ViewerApp(window_type="offscreen")
    except Exception as exc:
        pytest.skip(f"offscreen window unavailable: {exc}")

    try:
        # 1. On launch, waiting_to_start is True and Start button is visible
        assert app.waiting_to_start is True
        assert app.paused is True
        assert not app._start_btn.isHidden()

        # Stepping frames while waiting does not advance distance
        for _ in range(5):
            app.taskMgr.step()
        assert app.core.state.distance == 0

        # 2. Clicking Start begins the run and hides the Start button
        app._start_run()
        assert app.waiting_to_start is False
        assert app.paused is False
        assert app._start_btn.isHidden()

        # 3. Clicking Restart resets the run and waits for Start again (no auto-start)
        app._apply_config_and_restart()
        assert app.waiting_to_start is True
        assert app.paused is True
        assert not app._start_btn.isHidden()
        assert app.core.state.distance == 0
    finally:
        try:
            app.taskMgr.remove("game_update")
        except Exception:
            pass
        try:
            app.destroy()
        except Exception:
            pass


def test_hud_banner_uses_ascii_only_and_mentions_p_on_ready():
    try:
        from viewer.app import ViewerApp
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"viewer import failed: {exc}")

    try:
        app = ViewerApp(window_type="offscreen")
    except Exception as exc:
        pytest.skip(f"offscreen window unavailable: {exc}")

    try:
        app.hud.update(
            coins=0, distance=0, speed=1.0, score=0.0,
            agent_name="Human (You)", paused=True, crashed=False,
            seed=42, k=8, waiting_to_start=True,
        )
        ready_sub = app.hud.banner_sub.getText()
        assert "P" in ready_sub
        assert ready_sub.isascii()

        app.hud.update(
            coins=0, distance=2, speed=1.0, score=-100.0,
            agent_name="Human (You)", paused=False, crashed=True,
            seed=42, k=8, waiting_to_start=False,
        )
        crash_sub = app.hud.banner_sub.getText()
        assert "\u00b7" not in crash_sub
        assert crash_sub.isascii()
    finally:
        try:
            app.taskMgr.remove("game_update")
        except Exception:
            pass
        try:
            app.destroy()
        except Exception:
            pass


def test_panel_anchored_to_right_edge_and_k_slider_capped():
    try:
        from viewer.app import ViewerApp
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"viewer import failed: {exc}")

    try:
        app = ViewerApp(window_type="offscreen")
    except Exception as exc:
        pytest.skip(f"offscreen window unavailable: {exc}")

    try:
        assert app.panel.getParent() == app.a2dRightCenter
        # Right edge of panel frame (-0.44 + 0.42 = -0.02) stays inside right screen edge (0.0)
        right_edge = app.panel.getX() + app.panel["frameSize"][1]
        assert right_edge <= 0.01
        assert app._k_slider["range"] == (1, 16)
    finally:
        try:
            app.taskMgr.remove("game_update")
        except Exception:
            pass
        try:
            app.destroy()
        except Exception:
            pass
