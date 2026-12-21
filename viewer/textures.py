"""Procedural PNM textures generated at viewer startup (no downloads)."""

from __future__ import annotations

import math
import random
from typing import Dict, Tuple

from panda3d.core import PNMImage, Texture

Color3 = Tuple[float, float, float]


def _tex_from_image(img: PNMImage, name: str, repeat: bool = True) -> Texture:
    tex = Texture(name)
    tex.load(img)
    wrap = Texture.WM_repeat if repeat else Texture.WM_clamp
    tex.setWrapU(wrap)
    tex.setWrapV(wrap)
    tex.setMagfilter(Texture.FT_linear)
    tex.setMinfilter(Texture.FT_linear_mipmap_linear)
    tex.setAnisotropicDegree(4)
    return tex


def _hash2(x: int, y: int, seed: int) -> float:
    n = (x * 374761393 + y * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n & 0xFFFFFF) / float(0xFFFFFF)


def _value_noise(x: float, y: float, seed: int) -> float:
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - x0, y - y0
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)
    v00 = _hash2(x0, y0, seed)
    v10 = _hash2(x0 + 1, y0, seed)
    v01 = _hash2(x0, y0 + 1, seed)
    v11 = _hash2(x0 + 1, y0 + 1, seed)
    return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy


def _fbm(x: float, y: float, seed: int, octaves: int = 4) -> float:
    amp, freq, total, norm = 1.0, 1.0, 0.0, 0.0
    for i in range(octaves):
        total += amp * _value_noise(x * freq, y * freq, seed + i * 19)
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / max(1e-6, norm)


def make_ballast(size: int = 128) -> Texture:
    img = PNMImage(size, size)
    rng = random.Random(11)
    for y in range(size):
        for x in range(size):
            n = _fbm(x / 18.0, y / 18.0, 3, 5)
            g = 0.28 + 0.16 * n
            # gravel chips
            if rng.random() < 0.08:
                g += rng.uniform(-0.08, 0.12)
            r = g * 0.95
            b = g * 0.88
            img.setXel(x, y, r, g, b)
    return _tex_from_image(img, "ballast")


def make_wood(size: int = 64) -> Texture:
    img = PNMImage(size, size)
    for y in range(size):
        for x in range(size):
            grain = 0.5 + 0.5 * math.sin((x * 0.55) + 2.2 * _fbm(x / 10.0, y / 6.0, 7, 3))
            n = _fbm(x / 8.0, y / 14.0, 9, 3)
            r = 0.32 + 0.16 * grain + 0.06 * n
            g = 0.20 + 0.10 * grain + 0.04 * n
            b = 0.10 + 0.05 * grain
            img.setXel(x, y, r, g, b)
    return _tex_from_image(img, "wood")


def make_steel(size: int = 64) -> Texture:
    img = PNMImage(size, size)
    for y in range(size):
        for x in range(size):
            n = _fbm(x / 7.0, y / 20.0, 13, 3)
            v = 0.55 + 0.18 * n + 0.08 * math.sin(y * 0.4)
            img.setXel(x, y, v * 0.92, v * 0.95, v)
    return _tex_from_image(img, "steel")


def make_concrete(size: int = 64) -> Texture:
    img = PNMImage(size, size)
    for y in range(size):
        for x in range(size):
            n = _fbm(x / 12.0, y / 12.0, 21, 4)
            v = 0.42 + 0.10 * n
            img.setXel(x, y, v, v * 1.01, v * 0.98)
    return _tex_from_image(img, "concrete")


def make_facade(seed: int, lit: bool = True, size: int = 128) -> Texture:
    """Building facade with a window grid. Some windows glow."""
    img = PNMImage(size, size)
    rng = random.Random(seed)
    wall = (
        0.28 + rng.random() * 0.18,
        0.30 + rng.random() * 0.16,
        0.34 + rng.random() * 0.16,
    )
    cols, rows = 6, 10
    cw, rh = size / cols, size / rows
    for y in range(size):
        for x in range(size):
            n = _fbm(x / 20.0, y / 20.0, seed, 3)
            img.setXel(
                x,
                y,
                wall[0] + 0.04 * n,
                wall[1] + 0.04 * n,
                wall[2] + 0.04 * n,
            )
    for row in range(rows):
        for col in range(cols):
            x0 = int(col * cw + cw * 0.22)
            x1 = int(col * cw + cw * 0.78)
            y0 = int(row * rh + rh * 0.22)
            y1 = int(row * rh + rh * 0.72)
            on = lit and rng.random() < 0.42
            if on:
                warm = rng.random() < 0.7
                colr = (0.95, 0.82, 0.45) if warm else (0.55, 0.75, 0.95)
            else:
                colr = (0.08, 0.10, 0.14)
            for y in range(max(0, y0), min(size, y1)):
                for x in range(max(0, x0), min(size, x1)):
                    img.setXel(x, y, *colr)
    return _tex_from_image(img, f"facade_{seed}", repeat=True)


def make_hazard(size: int = 64) -> Texture:
    img = PNMImage(size, size)
    for y in range(size):
        for x in range(size):
            band = ((x + y) // 8) % 2
            if band == 0:
                img.setXel(x, y, 0.95, 0.72, 0.08)
            else:
                img.setXel(x, y, 0.08, 0.08, 0.09)
    return _tex_from_image(img, "hazard")


def make_sky(width: int = 8, height: int = 128) -> Texture:
    img = PNMImage(width, height)
    zenith = (0.18, 0.38, 0.72)
    mid = (0.42, 0.62, 0.88)
    horizon = (0.78, 0.74, 0.66)
    for y in range(height):
        t = y / max(1, height - 1)  # 0 top → 1 bottom in PNM? PNM y=0 is top
        # We want top of image = zenith
        if t < 0.55:
            u = t / 0.55
            c = tuple(zenith[i] * (1 - u) + mid[i] * u for i in range(3))
        else:
            u = (t - 0.55) / 0.45
            c = tuple(mid[i] * (1 - u) + horizon[i] * u for i in range(3))
        for x in range(width):
            img.setXel(x, y, *c)
    return _tex_from_image(img, "sky", repeat=False)


def make_platform(size: int = 64) -> Texture:
    img = PNMImage(size, size)
    for y in range(size):
        for x in range(size):
            n = _fbm(x / 10.0, y / 10.0, 31, 3)
            v = 0.38 + 0.08 * n
            # tile grout
            if x % 16 == 0 or y % 16 == 0:
                v *= 0.82
            img.setXel(x, y, v, v * 0.99, v * 0.96)
    return _tex_from_image(img, "platform")


class TextureBank:
    """Lazy cache of procedural textures."""

    def __init__(self) -> None:
        self._cache: Dict[str, Texture] = {}
        self.ballast = self._get("ballast", make_ballast)
        self.wood = self._get("wood", make_wood)
        self.steel = self._get("steel", make_steel)
        self.concrete = self._get("concrete", make_concrete)
        self.hazard = self._get("hazard", make_hazard)
        self.sky = self._get("sky", make_sky)
        self.platform = self._get("platform", make_platform)
        self.facades = [make_facade(40 + i) for i in range(5)]

    def _get(self, key: str, factory) -> Texture:
        if key not in self._cache:
            self._cache[key] = factory()
        return self._cache[key]
