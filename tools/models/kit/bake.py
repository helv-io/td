"""Turns a Model into one skinned, textured mesh with sampled clips.
Runs inside Blender for meshing, decimation, unwrapping and ray casts."""
import math, os, tempfile
import numpy as np
import bpy, bmesh, openvdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from .geo import Mesh, norm, sstep, lerp, vnormals, weld_ids, smin, smax
from .model import Part
from .paint import Texel


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_object(name, v, f):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def activate(ob):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def drop(ob):
    me = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)


def tris_of(me):
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v)
    f = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", f)
    return v.reshape(-1, 3), f.reshape(-1, 3).astype(np.int64)


# ---------------------------------------------------------------- sculpts
def mesh_sculpt(S):
    adds = [it for it in S.items if it[0] == "add"]
    lo = np.min([s.lo for _, s, *_ in adds], 0); hi = np.max([s.hi for _, s, *_ in adds], 0)
    ext = (hi - lo).max()
    h = S.res or ext / 110
    pad = max(it[4] for it in S.items) + 3 * h
    lo = lo - pad; hi = hi + pad
    N = np.ceil((hi - lo) / h).astype(int) + 1
    D = np.full(N, 1e3, np.float32)
    for op, s, _, _, k in S.items:
        m = k + 3 * h
        a = np.clip(np.floor((s.lo - m - lo) / h).astype(int), 0, N - 1)
        b = np.clip(np.ceil((s.hi + m - lo) / h).astype(int) + 1, 1, N)
        if np.any(b <= a):
            continue
        ax = [lo[i] + h * np.arange(a[i], b[i]) for i in range(3)]
        P = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        e = s(P).reshape(b - a)
        sl = tuple(slice(a[i], b[i]) for i in range(3))
        D[sl] = smin(D[sl], e, k) if op == "add" else smax(D[sl], -e, k)
    if S.disp:
        idx = np.argwhere(np.abs(D) < h * 8)
        D[tuple(idx.T)] += S.disp(lo + idx * h)
    D = np.pad(D, 1, constant_values=1.0); lo = lo - h
    g = openvdb.FloatGrid(1.0)
    g.copyFromArray(np.minimum(D, h * 20))
    pts, tri, quad = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
    v = lo + np.asarray(pts, float) * h
    ob = to_object(S.name, v, list(map(tuple, quad)) + list(map(tuple, tri)))
    activate(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=h * 0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    total = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if total > S.tris:
        md = ob.modifiers.new("d", "DECIMATE")
        md.ratio = S.tris / total
        md.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="d")
    v, f = tris_of(ob.data)
    drop(ob)
    # normals from the field itself keep the low mesh looking smooth
    e = h * 1.5
    n = np.stack([S.field(v + o) - S.field(v - o) for o in np.eye(3) * e], 1)
    vn = vnormals(v, f)
    n = norm(n)
    bad = (n * vn).sum(1) < 0.3
    n[bad] = vn[bad]

    W = S.m.weights(v, S.weigh(v))
    W = smooth_weights(v, f, W, 2)
    return Part(Mesh(v, f, n), None, W, S.texel, S)


def smooth_weights(v, f, W, it):
    for _ in range(it):
        acc = W.copy(); cnt = np.ones(len(v))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(acc, f[:, a], W[f[:, b]]); np.add.at(cnt, f[:, a], 1)
            np.add.at(acc, f[:, b], W[f[:, a]]); np.add.at(cnt, f[:, b], 1)
        W = acc / cnt[:, None]
    return W


def shade_sculpt(S, t, unit):
    """Colour and finish of texels on a sculpt."""
    n = len(t.p)
    adds = [it for it in S.items if it[0] == "add"]
    mats, col = [], []
    for _, _, _, m, _ in adds:
        if m not in mats:
            mats.append(m)
        col.append(mats.index(m))
    D = np.full((n, len(mats)), 1e3)
    for j, (_, s, _, _, _) in enumerate(adds):
        near = np.all((t.p > s.lo - 0.2 * unit) & (t.p < s.hi + 0.2 * unit), 1)
        if near.any():
            D[near, col[j]] = np.minimum(D[near, col[j]], s(t.p[near]))
    layers = [(m, np.exp(-np.maximum(D[:, i] - D.min(1, keepdims=True)[:, 0], 0) / max(S.soft, 1e-6))) for i, m in enumerate(mats)]
    tot = sum(w for _, w in layers)
    C, F = np.zeros((n, 3)), np.zeros((n, 3))

    def ev(m, w):
        sel = np.nonzero(w > 0.01)[0]
        if not len(sel):
            return sel, None, None
        sub = Texel(t.p[sel], t.n[sel], t.uv[sel])
        return sel, m(sub, unit), np.array([m.metal, m.gloss, m.glow])
    for m, w in layers:
        w = w / tot
        sel, c, fin = ev(m, w)
        if c is not None:
            C[sel] += c * w[sel, None]; F[sel] += fin * w[sel, None]
    over = [(1 - sstep(k * 0.25, k * 0.25 + S.soft * 3, s(t.p)), m) for op, s, _, m, k in S.items if op == "sub" and m is not None]
    over += [(np.broadcast_to(np.asarray(fn(t), float), (n,)), m) for fn, m in S.paints]
    for w, m in over:
        w = np.clip(w, 0, 1)
        sel, c, fin = ev(m, w)
        if c is not None:
            C[sel] = lerp(C[sel], c, w[sel, None]); F[sel] = lerp(F[sel], fin, w[sel, None])
    return C, F


# ---------------------------------------------------------------- unwrap and bake
def unwrap(parts, margin):
    vs, fs, off = [], [], 0
    for p in parts:
        # weld each part so that hard edges do not shatter the layout
        ids = weld_ids(p.mesh.v, 1e-5)
        u = np.zeros((ids.max() + 1, 3)); u[ids] = p.mesh.v
        f = ids[p.mesh.f]
        vs.append(u); fs.append(f + off); off += len(u)
    V_, F_ = np.vstack(vs), np.vstack(fs)
    ob = to_object("unwrap", V_, F_)
    activate(ob)
    me = ob.data
    assert len(me.polygons) == len(F_), "duplicate faces"
    me.uv_layers.new(name="uv")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 3, 2)
    o = 0
    for p in parts:
        k = len(p.mesh.f)
        if p.texel != 1.0:
            uv[o:o + k] *= p.texel
        o += k
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=margin, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2); me.uv_layers.active.data.foreach_get("uv", uv)
    drop(ob)
    return uv.reshape(-1, 3, 2)


def raster(uv, N):
    """For each covered texel: triangle and barycentric weights."""
    T = np.full((N, N), -1, np.int32); B = np.zeros((N, N, 3), np.float32)
    P = uv * N
    for i, (a, b, c) in enumerate(P):
        x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int), N)
        if x1 <= x0 or y1 <= y0:
            continue
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-10:
            continue
        ys, xs = np.mgrid[y0:y1, x0:x1] + 0.5
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        # grow a little so that slivers still get texels
        tol = 1.2 / max(1.0, math.sqrt(abs(d)))
        sub = T[y0:y1, x0:x1]
        take = inside | ((sub < 0) & (w0 > -tol) & (w1 > -tol) & (w2 > -tol))
        sub[take] = i
        B[y0:y1, x0:x1][take] = np.stack([w0, w1, w2], -1)[take]
    return T, B


def dilate(img, mask, it=8):
    img = img.copy(); mask = mask.copy()
    for _ in range(it):
        acc = np.zeros_like(img); cnt = np.zeros(mask.shape)
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m2 = np.roll(mask, s, ax)
            acc += np.roll(img, s, ax) * m2[..., None]; cnt += m2
        new = (~mask) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        mask |= new
    img[~mask] = img[mask].mean(0)
    return img


def occlusion(v, n, f, reach, rays=24):
    tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
    k = np.arange(rays) + 0.5
    r = np.sqrt(k / rays); a = k * 2.39996
    H = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
    out = np.ones(len(v))
    cache = {}
    for i in range(len(v)):
        key = (*np.round(v[i], 4), *np.round(n[i], 1))
        if key in cache:
            out[i] = cache[key]; continue
        N = n[i]
        t = norm(np.cross(N, [0.3, 0.5, 0.8] if abs(N[2]) < 0.9 else [1, 0, 0])); b = np.cross(N, t)
        o = Vector(v[i] + N * reach * 0.02)
        occ = 0.0
        for d in H @ np.stack([t, b, N]):
            hit = tree.ray_cast(o, Vector(d), reach)
            if hit[0] is not None:
                occ += 1 - hit[3] / reach
        out[i] = cache[key] = 1 - occ / rays
    return out


def curvature(v, n, f):
    """Per vertex: > 0 on ridges, < 0 in creases."""
    ids = weld_ids(v, 1e-5)
    k = ids.max() + 1
    P = np.zeros((k, 3)); P[ids] = v
    N = np.zeros((k, 3)); np.add.at(N, ids, n); N = norm(N)
    F = ids[f]
    acc = np.zeros(k); cnt = np.zeros(k)
    for a, b in ((0, 1), (1, 2), (2, 0), (1, 0), (2, 1), (0, 2)):
        i, j = F[:, a], F[:, b]
        e = P[j] - P[i]
        c = -((e * N[i]).sum(1)) / np.maximum(np.linalg.norm(e, axis=1), 1e-9)
        np.add.at(acc, i, c); np.add.at(cnt, i, 1)
    c = acc / np.maximum(cnt, 1)
    return c[ids]


def clean(p):
    """Drop degenerate and duplicate triangles."""
    m = p.mesh
    ids = weld_ids(m.v, 1e-5)[m.f]
    ok = (ids[:, 0] != ids[:, 1]) & (ids[:, 1] != ids[:, 2]) & (ids[:, 0] != ids[:, 2])
    _, first = np.unique(np.sort(ids, 1), axis=0, return_index=True)
    keep = np.zeros(len(ok), bool); keep[first] = True
    m.normals()
    m.f = m.f[ok & keep]


def bake(model, log=print):
    parts = [mesh_sculpt(S) for S in model.sculpts] + model.parts
    for p in model.parts:
        p.W = model.weights(p.mesh.v, *p.W)
    for p in parts:
        clean(p)
    parts = [p for p in parts if len(p.mesh.f)]
    if hasattr(model, "regroup"):
        model.regroup(parts)
    N = model.tex
    uv = unwrap(parts, 3.0 / N)
    off, vs, ns, fs, ws, luv, owner = 0, [], [], [], [], [], []
    for i, p in enumerate(parts):
        m = p.mesh
        vs.append(m.v); ns.append(m.normals()); fs.append(m.f + off); ws.append(p.W); luv.append(m.uv)
        owner += [i] * len(m.f); off += len(m.v)
    v, n, f, W, luv, owner = np.vstack(vs), np.vstack(ns), np.vstack(fs), np.vstack(ws), np.vstack(luv), np.array(owner)
    log(f"  {model.name}: {len(f)} triangles, {len(model.bones)} bones")
    ao = occlusion(v, n, f, model.unit * model.meta.get("ao_reach", 0.22))
    curv = np.zeros(len(v))
    o = 0
    for p in parts:
        k = len(p.mesh.v); ao[o:o + k] = 1 - (1 - ao[o:o + k]) * p.ao
        if p.sculpt:
            # how open the field is just off the surface
            r = model.unit * 0.025
            pv, pn = p.mesh.v, p.mesh.n
            out_ = p.sculpt.field(pv + pn * r) / r
            in_ = -p.sculpt.field(pv - pn * r) / r
            curv[o:o + k] = np.clip((out_ - in_) * 1.6, -1, 1)
        else:
            curv[o:o + k] = np.clip(curvature(p.mesh.v, p.mesh.normals(), p.mesh.f) * 2.5 - 0.3, -1, 1) * 0.7
        o += k

    T, B = raster(uv, N)
    ys, xs = np.nonzero(T >= 0)
    ti = T[ys, xs]; bw = np.clip(B[ys, xs], 0, 1); bw /= bw.sum(1, keepdims=True)
    tri = f[ti]
    at = lambda A: (A[tri] * bw[..., None]).sum(1)
    P, Nn, L = at(v), norm(at(n)), at(luv)
    A = (ao[tri] * bw).sum(1)
    K = (curv[tri] * bw).sum(1)
    C, F = np.zeros((len(ti), 3)), np.zeros((len(ti), 3))
    for i, p in enumerate(parts):
        sel = np.nonzero(owner[ti] == i)[0]
        if not len(sel):
            continue
        t = Texel(P[sel], Nn[sel], L[sel])
        if p.sculpt:
            C[sel], F[sel] = shade_sculpt(p.sculpt, t, model.unit)
        else:
            m = p.mats[0]
            C[sel] = m(t, model.unit); F[sel] = (m.metal, m.gloss, m.glow)
    # painted light: occlusion in a cool tint and a gentle top-down gradient
    z0, z1 = v[:, 2].min(), v[:, 2].max()
    hgt = (P[:, 2] - z0) / max(z1 - z0, 1e-6)
    shade = (0.38 + 0.62 * A ** 1.3)[:, None]
    lit = C * lerp(np.array([0.42, 0.36, 0.5]), np.ones(3), (shade - 0.38) / 0.62)
    lit *= (0.84 + 0.24 * hgt + 0.08 * Nn[:, 2])[:, None]
    # ridges catch light and creases sink, as a painter would have it
    up, dn = np.maximum(K, 0)[:, None], np.maximum(-K, 0)[:, None]
    lit = lit + up * (0.10 + 0.22 * F[:, 0:1]) * (lit * 0.8 + 0.12) * np.array([1.0, 0.95, 0.85])
    lit = lit * (1 - dn * np.array([0.38, 0.45, 0.36]))
    C = np.clip(lerp(lit, C, F[:, 2:3]), 0, 1)
    img = np.zeros((N, N, 3)); img[ys, xs] = C
    img = dilate(img, T >= 0)

    # finish per vertex
    fin = np.zeros((len(v), 3)); cnt = np.zeros(len(v))
    for j in range(3):
        np.add.at(fin, tri[:, j], F * bw[:, j, None]); np.add.at(cnt, tri[:, j], bw[:, j])
    fin /= np.maximum(cnt, 1e-6)[:, None]

    # split vertices along uv seams
    key = np.concatenate([f.reshape(-1, 1), np.round(uv.reshape(-1, 2) * 8192)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    src = f.reshape(-1)[first]
    J = np.argsort(-W, 1)[:, :4]
    Wt = np.take_along_axis(W, J, 1)
    Wt[Wt < 0.01] = 0
    Wt /= Wt.sum(1, keepdims=True)
    if J.shape[1] < 4:
        padn = 4 - J.shape[1]
        J = np.pad(J, ((0, 0), (0, padn))); Wt = np.pad(Wt, ((0, 0), (0, padn)))
    return dict(v=v[src], n=n[src], uv=uv.reshape(-1, 2)[first], f=inv.reshape(-1, 3), j=J[src], w=Wt[src], fin=fin[src], img=img)


def encode(img, fmt="JPEG", quality=88):
    N = img.shape[0]
    im = bpy.data.images.new("bake", N, N, alpha=False)
    im.pixels.foreach_set(np.dstack([img, np.ones((N, N))]).astype(np.float32).ravel())
    path = os.path.join(tempfile.mkdtemp(), "t." + fmt.lower())
    im.filepath_raw = path; im.file_format = fmt
    im.save(filepath=path, quality=quality)
    bpy.data.images.remove(im)
    return open(path, "rb").read()


# ---------------------------------------------------------------- clips
def sample(model):
    out = {}
    for name, c in model.clips.items():
        n = max(2, round(c.dur * c.fps))
        frames = []
        for i in range(n + 1):
            t = i / n
            p = model.pose()
            r = c.fn(p, (t % 1.0) if c.loop else t)
            frames.append(r if r is not None else p)
        out[name] = frames
    return out
