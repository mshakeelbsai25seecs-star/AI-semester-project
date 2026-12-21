"""Procedural meshes for the Layer 2 viewer (no external assets)."""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    Texture,
    TransparencyAttrib,
)

Color = Tuple[float, float, float, float]
Vec3T = Tuple[float, float, float]


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def exp_damp(current: float, target: float, rate: float, dt: float) -> float:
    """Frame-rate independent exponential approach toward ``target``."""
    if dt <= 0.0:
        return current
    t = 1.0 - math.exp(-max(0.0, rate) * dt)
    return current + (target - current) * t


def _rot_hpr(x: float, y: float, z: float, h: float, p: float, r: float) -> Vec3T:
    """Apply Panda3D HPR (degrees) to a point. H=Z, P=X, R=Y."""
    if h == 0.0 and p == 0.0 and r == 0.0:
        return (x, y, z)
    hr, pr, rr = math.radians(h), math.radians(p), math.radians(r)
    # Roll (Y)
    if r != 0.0:
        cr, sr = math.cos(rr), math.sin(rr)
        x, z = x * cr + z * sr, -x * sr + z * cr
    # Pitch (X)
    if p != 0.0:
        cp, sp = math.cos(pr), math.sin(pr)
        y, z = y * cp - z * sp, y * sp + z * cp
    # Heading (Z)
    if h != 0.0:
        ch, sh = math.cos(hr), math.sin(hr)
        x, y = x * ch - y * sh, x * sh + y * ch
    return (x, y, z)


class MeshBuilder:
    """Accumulate colored (optionally textured) triangles into one Geom."""

    def __init__(self, name: str = "mesh") -> None:
        self.name = name
        self._fmt = GeomVertexFormat.getV3n3c4t2()
        self._vdata = GeomVertexData(name, self._fmt, Geom.UHStatic)
        self._vertex = GeomVertexWriter(self._vdata, "vertex")
        self._normal = GeomVertexWriter(self._vdata, "normal")
        self._color = GeomVertexWriter(self._vdata, "color")
        self._uv = GeomVertexWriter(self._vdata, "texcoord")
        self._tris = GeomTriangles(Geom.UHStatic)
        self._i = 0

    def _emit(
        self,
        pos: Vec3T,
        nrm: Vec3T,
        color: Color,
        uv: Tuple[float, float] = (0.0, 0.0),
    ) -> int:
        self._vertex.addData3(*pos)
        self._normal.addData3(*nrm)
        self._color.addData4(*color)
        self._uv.addData2(*uv)
        idx = self._i
        self._i += 1
        return idx

    def add_tri(
        self,
        p0: Vec3T,
        p1: Vec3T,
        p2: Vec3T,
        nrm: Vec3T,
        color: Color,
        uv0: Tuple[float, float] = (0.0, 0.0),
        uv1: Tuple[float, float] = (1.0, 0.0),
        uv2: Tuple[float, float] = (0.5, 1.0),
    ) -> None:
        i0 = self._emit(p0, nrm, color, uv0)
        i1 = self._emit(p1, nrm, color, uv1)
        i2 = self._emit(p2, nrm, color, uv2)
        self._tris.addVertices(i0, i1, i2)

    def add_quad(
        self,
        p0: Vec3T,
        p1: Vec3T,
        p2: Vec3T,
        p3: Vec3T,
        nrm: Vec3T,
        color: Color,
        uv_scale: Tuple[float, float] = (1.0, 1.0),
    ) -> None:
        su, sv = uv_scale
        i0 = self._emit(p0, nrm, color, (0.0, 0.0))
        i1 = self._emit(p1, nrm, color, (su, 0.0))
        i2 = self._emit(p2, nrm, color, (su, sv))
        i3 = self._emit(p3, nrm, color, (0.0, sv))
        self._tris.addVertices(i0, i1, i2)
        self._tris.addVertices(i0, i2, i3)

    def add_box(
        self,
        sx: float,
        sy: float,
        sz: float,
        color: Color,
        pos: Sequence[float] = (0.0, 0.0, 0.0),
        hpr: Sequence[float] = (0.0, 0.0, 0.0),
        uv_scale: Tuple[float, float] = (1.0, 1.0),
    ) -> None:
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        corners = [
            (-hx, -hy, -hz),
            (hx, -hy, -hz),
            (hx, hy, -hz),
            (-hx, hy, -hz),
            (-hx, -hy, hz),
            (hx, -hy, hz),
            (hx, hy, hz),
            (-hx, hy, hz),
        ]
        faces = (
            ((0, 1, 2, 3), (0.0, 0.0, -1.0)),
            ((4, 7, 6, 5), (0.0, 0.0, 1.0)),
            ((0, 4, 5, 1), (0.0, -1.0, 0.0)),
            ((2, 6, 7, 3), (0.0, 1.0, 0.0)),
            ((0, 3, 7, 4), (-1.0, 0.0, 0.0)),
            ((1, 5, 6, 2), (1.0, 0.0, 0.0)),
        )
        h, p, r = float(hpr[0]), float(hpr[1]), float(hpr[2])
        ox, oy, oz = float(pos[0]), float(pos[1]), float(pos[2])
        world = []
        for c in corners:
            rx, ry, rz = _rot_hpr(*c, h, p, r)
            world.append((rx + ox, ry + oy, rz + oz))
        for idxs, nrm in faces:
            wn = _rot_hpr(*nrm, h, p, r)
            pts = [world[i] for i in idxs]
            self.add_quad(pts[0], pts[1], pts[2], pts[3], wn, color, uv_scale)

    def add_cylinder(
        self,
        radius: float,
        height: float,
        color: Color,
        pos: Sequence[float] = (0.0, 0.0, 0.0),
        hpr: Sequence[float] = (0.0, 0.0, 0.0),
        segments: int = 12,
        radius_top: Optional[float] = None,
        caps: bool = True,
    ) -> None:
        """Cylinder along local +Z, centered at origin."""
        segs = max(6, int(segments))
        rt = radius if radius_top is None else float(radius_top)
        hz = height * 0.5
        h, p, r = float(hpr[0]), float(hpr[1]), float(hpr[2])
        ox, oy, oz = float(pos[0]), float(pos[1]), float(pos[2])

        def xf(pt: Vec3T) -> Vec3T:
            rx, ry, rz = _rot_hpr(*pt, h, p, r)
            return (rx + ox, ry + oy, rz + oz)

        def xn(n: Vec3T) -> Vec3T:
            return _rot_hpr(*n, h, p, r)

        for i in range(segs):
            a0 = (2.0 * math.pi * i) / segs
            a1 = (2.0 * math.pi * (i + 1)) / segs
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            b0 = (radius * c0, radius * s0, -hz)
            b1 = (radius * c1, radius * s1, -hz)
            t0 = (rt * c0, rt * s0, hz)
            t1 = (rt * c1, rt * s1, hz)
            n0 = (c0, s0, 0.0)
            n1 = (c1, s1, 0.0)
            # two triangles with averaged-ish normals per vertex via quads of unique verts
            i_b0 = self._emit(xf(b0), xn(n0), color, (i / segs, 0.0))
            i_b1 = self._emit(xf(b1), xn(n1), color, ((i + 1) / segs, 0.0))
            i_t1 = self._emit(xf(t1), xn(n1), color, ((i + 1) / segs, 1.0))
            i_t0 = self._emit(xf(t0), xn(n0), color, (i / segs, 1.0))
            self._tris.addVertices(i_b0, i_b1, i_t1)
            self._tris.addVertices(i_b0, i_t1, i_t0)

        if caps:
            bot_c = xf((0.0, 0.0, -hz))
            top_c = xf((0.0, 0.0, hz))
            nb = xn((0.0, 0.0, -1.0))
            nt = xn((0.0, 0.0, 1.0))
            for i in range(segs):
                a0 = (2.0 * math.pi * i) / segs
                a1 = (2.0 * math.pi * (i + 1)) / segs
                b0 = xf((radius * math.cos(a0), radius * math.sin(a0), -hz))
                b1 = xf((radius * math.cos(a1), radius * math.sin(a1), -hz))
                t0 = xf((rt * math.cos(a0), rt * math.sin(a0), hz))
                t1 = xf((rt * math.cos(a1), rt * math.sin(a1), hz))
                self.add_tri(bot_c, b1, b0, nb, color)
                self.add_tri(top_c, t0, t1, nt, color)

    def add_sphere(
        self,
        radius: float,
        color: Color,
        pos: Sequence[float] = (0.0, 0.0, 0.0),
        stacks: int = 8,
        slices: int = 12,
        scale: Sequence[float] = (1.0, 1.0, 1.0),
    ) -> None:
        stacks = max(4, int(stacks))
        slices = max(6, int(slices))
        sx, sy, sz = float(scale[0]), float(scale[1]), float(scale[2])
        ox, oy, oz = float(pos[0]), float(pos[1]), float(pos[2])

        def pt(st: int, sl: int) -> Tuple[Vec3T, Vec3T]:
            v = st / stacks
            u = sl / slices
            phi = math.pi * v
            th = 2.0 * math.pi * u
            nx = math.sin(phi) * math.cos(th)
            ny = math.sin(phi) * math.sin(th)
            nz = math.cos(phi)
            px = ox + radius * nx * sx
            py = oy + radius * ny * sy
            pz = oz + radius * nz * sz
            # renormalize normal after non-uniform scale
            nnx, nny, nnz = nx / max(1e-6, sx), ny / max(1e-6, sy), nz / max(1e-6, sz)
            ln = math.sqrt(nnx * nnx + nny * nny + nnz * nnz) or 1.0
            return (px, py, pz), (nnx / ln, nny / ln, nnz / ln)

        for st in range(stacks):
            for sl in range(slices):
                p00, n00 = pt(st, sl)
                p10, n10 = pt(st, sl + 1)
                p01, n01 = pt(st + 1, sl)
                p11, n11 = pt(st + 1, sl + 1)
                i00 = self._emit(p00, n00, color, (sl / slices, 1.0 - st / stacks))
                i10 = self._emit(p10, n10, color, ((sl + 1) / slices, 1.0 - st / stacks))
                i11 = self._emit(p11, n11, color, ((sl + 1) / slices, 1.0 - (st + 1) / stacks))
                i01 = self._emit(p01, n01, color, (sl / slices, 1.0 - (st + 1) / stacks))
                if st != 0:
                    self._tris.addVertices(i00, i01, i11)
                if st != stacks - 1:
                    self._tris.addVertices(i00, i11, i10)

    def add_wedge(
        self,
        length: float,
        width: float,
        height: float,
        color: Color,
        pos: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        """Ramp rising along +Y (low at -Y, high at +Y), base on z=0."""
        hw = width * 0.5
        hl = length * 0.5
        ox, oy, oz = float(pos[0]), float(pos[1]), float(pos[2])
        pts = [
            (-hw + ox, -hl + oy, 0.0 + oz),
            (hw + ox, -hl + oy, 0.0 + oz),
            (hw + ox, hl + oy, 0.0 + oz),
            (-hw + ox, hl + oy, 0.0 + oz),
            (hw + ox, hl + oy, height + oz),
            (-hw + ox, hl + oy, height + oz),
        ]
        slope_n = (0.0, -height, length)
        ln = math.sqrt(slope_n[1] ** 2 + slope_n[2] ** 2) or 1.0
        sn = (0.0, slope_n[1] / ln, slope_n[2] / ln)
        self.add_tri(pts[0], pts[1], pts[4], sn, color)
        self.add_tri(pts[0], pts[4], pts[5], sn, color)
        self.add_quad(pts[3], pts[2], pts[4], pts[5], (0.0, 1.0, 0.0), color)
        self.add_tri(pts[0], pts[5], pts[3], (-1.0, 0.0, 0.0), color)
        self.add_tri(pts[1], pts[2], pts[4], (1.0, 0.0, 0.0), color)
        self.add_quad(pts[0], pts[3], pts[2], pts[1], (0.0, 0.0, -1.0), color)

    def node(self) -> GeomNode:
        geom = Geom(self._vdata)
        geom.addPrimitive(self._tris)
        node = GeomNode(self.name)
        node.addGeom(geom)
        return node

    def attach(
        self,
        parent: NodePath,
        *,
        name: Optional[str] = None,
        texture: Optional[Texture] = None,
        transparent: bool = False,
        two_sided: bool = True,
        unlit: bool = False,
    ) -> NodePath:
        np = parent.attachNewNode(self.node())
        if name:
            np.setName(name)
        if texture is not None:
            np.setTexture(texture, 1)
        if transparent:
            np.setTransparency(TransparencyAttrib.MAlpha)
        if two_sided:
            np.setTwoSided(True)
        if unlit:
            np.setLightOff(1)
        return np


def _attach_builder(
    parent: NodePath,
    builder: MeshBuilder,
    pos: Sequence[float],
    name: str,
    transparent: bool,
    texture: Optional[Texture] = None,
) -> NodePath:
    np = builder.attach(parent, name=name, texture=texture, transparent=transparent)
    np.setPos(*pos)
    return np


def make_box(
    parent: NodePath,
    size: Sequence[float],
    color: Color,
    pos: Sequence[float] = (0, 0, 0),
    name: str = "box",
    transparent: bool = False,
    hpr: Sequence[float] = (0, 0, 0),
    texture: Optional[Texture] = None,
) -> NodePath:
    b = MeshBuilder(name)
    b.add_box(float(size[0]), float(size[1]), float(size[2]), color, hpr=hpr)
    np = _attach_builder(
        parent, b, pos, name, transparent or color[3] < 0.999, texture=texture
    )
    return np


def make_wedge(
    parent: NodePath,
    length: float,
    width: float,
    height: float,
    color: Color,
    pos: Sequence[float] = (0, 0, 0),
    name: str = "wedge",
) -> NodePath:
    b = MeshBuilder(name)
    b.add_wedge(length, width, height, color)
    return _attach_builder(parent, b, pos, name, color[3] < 0.999)


def make_cylinder(
    parent: NodePath,
    radius: float,
    height: float,
    color: Color,
    pos: Sequence[float] = (0, 0, 0),
    name: str = "cyl",
    hpr: Sequence[float] = (0, 0, 0),
    segments: int = 12,
    radius_top: Optional[float] = None,
) -> NodePath:
    b = MeshBuilder(name)
    b.add_cylinder(radius, height, color, hpr=hpr, segments=segments, radius_top=radius_top)
    return _attach_builder(parent, b, pos, name, color[3] < 0.999)


def make_sphere(
    parent: NodePath,
    radius: float,
    color: Color,
    pos: Sequence[float] = (0, 0, 0),
    name: str = "sph",
    scale: Sequence[float] = (1, 1, 1),
) -> NodePath:
    b = MeshBuilder(name)
    b.add_sphere(radius, color, scale=scale)
    return _attach_builder(parent, b, pos, name, color[3] < 0.999)


def shade(color: Color, factor: float) -> Color:
    return (
        clamp(color[0] * factor, 0.0, 1.0),
        clamp(color[1] * factor, 0.0, 1.0),
        clamp(color[2] * factor, 0.0, 1.0),
        color[3],
    )


def mix(a: Color, b: Color, t: float) -> Color:
    t = clamp(t, 0.0, 1.0)
    return (
        lerp(a[0], b[0], t),
        lerp(a[1], b[1], t),
        lerp(a[2], b[2], t),
        lerp(a[3], b[3], t),
    )
