"""On-screen HUD: coins, distance, speed, agent name."""

from __future__ import annotations

from pathlib import Path

from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib


def load_ui_fonts(loader):
    """Load bundled DejaVu fonts, with a last-resort default."""
    assets = Path(__file__).resolve().parent / "assets"
    regular = assets / "DejaVuSans.ttf"
    bold = assets / "DejaVuSans-Bold.ttf"
    font = None
    font_bold = None
    if loader is not None:
        try:
            if regular.is_file():
                font = loader.loadFont(str(regular))
            if bold.is_file():
                font_bold = loader.loadFont(str(bold))
        except Exception:
            font = None
            font_bold = None
    return font, font_bold or font


class HUD:
    def __init__(self, loader=None) -> None:
        self.font, self.font_bold = load_ui_fonts(loader)
        font_kw = {"font": self.font} if self.font is not None else {}
        bold_kw = {"font": self.font_bold} if self.font_bold is not None else font_kw

        self.card = DirectFrame(
            frameColor=(0.04, 0.06, 0.09, 0.62),
            frameSize=(-1.32, -0.18, 0.72, 0.98),
            pos=(0, 0, 0),
        )
        self.card.setTransparency(TransparencyAttrib.MAlpha)

        self.agent_card = DirectFrame(
            frameColor=(0.04, 0.06, 0.09, 0.62),
            frameSize=(0.42, 1.32, 0.82, 0.98),
        )
        self.agent_card.setTransparency(TransparencyAttrib.MAlpha)

        self.title = OnscreenText(
            text="SUBWAY SURFERS LITE",
            pos=(-1.26, 0.90),
            scale=0.048,
            fg=(0.96, 0.86, 0.42, 1),
            align=TextNode.ALeft,
            mayChange=False,
            shadow=(0, 0, 0, 0.55),
            **bold_kw,
        )
        self.stats = OnscreenText(
            text="",
            pos=(-1.26, 0.82),
            scale=0.036,
            fg=(0.92, 0.94, 0.97, 1),
            align=TextNode.ALeft,
            mayChange=True,
            shadow=(0, 0, 0, 0.45),
            **font_kw,
        )
        self.meta = OnscreenText(
            text="",
            pos=(-1.26, 0.76),
            scale=0.030,
            fg=(0.70, 0.78, 0.88, 1),
            align=TextNode.ALeft,
            mayChange=True,
            shadow=(0, 0, 0, 0.4),
            **font_kw,
        )
        self.agent = OnscreenText(
            text="",
            pos=(1.26, 0.90),
            scale=0.040,
            fg=(0.72, 0.90, 1.0, 1),
            align=TextNode.ARight,
            mayChange=True,
            shadow=(0, 0, 0, 0.5),
            **bold_kw,
        )
        self.banner = OnscreenText(
            text="",
            pos=(0, 0.20),
            scale=0.078,
            fg=(1, 0.42, 0.34, 1),
            align=TextNode.ACenter,
            mayChange=True,
            shadow=(0, 0, 0, 0.75),
            **bold_kw,
        )
        self.banner_sub = OnscreenText(
            text="",
            pos=(0, 0.10),
            scale=0.040,
            fg=(0.96, 0.92, 0.82, 1),
            align=TextNode.ACenter,
            mayChange=True,
            shadow=(0, 0, 0, 0.65),
            **font_kw,
        )
        self.hint = OnscreenText(
            text="WASD / Arrows move   |   P pause   |   R restart   |   Esc quit",
            pos=(0, -0.92),
            scale=0.030,
            fg=(0.88, 0.90, 0.94, 0.9),
            align=TextNode.ACenter,
            mayChange=True,
            shadow=(0, 0, 0, 0.5),
            bg=(0.03, 0.04, 0.06, 0.45),
            **font_kw,
        )

    def update(
        self,
        *,
        coins: int,
        distance: int,
        speed: float,
        score: float,
        agent_name: str,
        paused: bool,
        crashed: bool,
        seed: int,
        k: int,
        body_status: str = "ground",
        hopping: bool = False,
        rolling: bool = False,
        waiting_to_start: bool = False,
    ) -> None:
        posture = body_status.upper()
        if hopping and body_status == "ground":
            posture = "JUMPING"
        elif rolling and body_status == "ground":
            posture = "ROLLING"
        self.stats.setText(
            f"Coins {coins}    Dist {distance}    Speed {speed:.2f}    Score {score:.1f}"
        )
        self.meta.setText(f"Seed {seed}    K {k}    {posture}")
        self.agent.setText(agent_name)
        if crashed:
            self.banner.setText("CRASHED")
            self.banner_sub.setText("Press R  |  Space  |  or Restart to reset")
            self.hint.setText("R / Space / Restart button - reset run with current settings")
        elif waiting_to_start:
            self.banner.setText("READY")
            self.banner_sub.setText("Click Start, Space, or P to begin")
            self.hint.setText("Start button / Space / P - begin run  |  R restart  |  Esc quit")
        elif paused:
            self.banner.setText("PAUSED")
            self.banner_sub.setText("Press P or Space to resume")
            self.hint.setText("WASD / Arrows move  |  P pause  |  R restart  |  Esc quit")
        else:
            self.banner.setText("")
            self.banner_sub.setText("")
            self.hint.setText("WASD / Arrows move  |  P pause  |  R restart  |  Esc quit")

    def destroy(self) -> None:
        for node in (
            self.title,
            self.stats,
            self.meta,
            self.agent,
            self.banner,
            self.banner_sub,
            self.hint,
        ):
            node.destroy()
        self.card.destroy()
        self.agent_card.destroy()
