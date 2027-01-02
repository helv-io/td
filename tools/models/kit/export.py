"""Builds the Blender scene for a baked model (mesh, armature, actions) and
exports it as glTF 2.0."""
import json, os, struct, tempfile
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector
from .bake import activate

# model space (x right, y forward) -> Blender (characters face -y)
C = np.diag([-1.0, -1.0, 1.0])
FPS = 24


def to_b(p):
    return np.asarray(p) @ C.T


def build_scene(model, M, clips, tex_path):
    sc = bpy.context.scene
    sc.render.fps = FPS
    v, n = to_b(M["v"]), to_b(M["n"])
    me = bpy.data.meshes.new(model.name)
    me.from_pydata(v.tolist(), [], M["f"].tolist())
    me.update()
    uvl = me.uv_layers.new(name="uv")
    li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    uvl.data.foreach_set("uv", M["uv"][li].ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(n.tolist())
    # finish: metal, gloss, glow
    att = me.attributes.new("_finish", "FLOAT_VECTOR", "POINT")
    att.data.foreach_set("vector", M["fin"].astype(np.float32).ravel())

    mat = bpy.data.materials.new(model.name)
    mat.use_nodes = True
    bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    tx = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(tex_path)
    tx.image.pack()
    mat.node_tree.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    mat.use_backface_culling = False
    me.materials.append(mat)

    ob = bpy.data.objects.new(model.name, me)
    sc.collection.objects.link(ob)

    arm = bpy.data.armatures.new(model.name + "_rig")
    rig = bpy.data.objects.new(model.name + "_rig", arm)
    sc.collection.objects.link(rig)
    activate(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = []
    for b in model.bones:
        e = arm.edit_bones.new(b.name)
        h = Vector(to_b(b.head))
        # every bone lies along +y, so its local axes are the model's axes
        e.head, e.tail, e.roll = h, h + Vector((0, model.unit * 0.06, 0)), 0.0
        if b.parent >= 0:
            e.parent = eb[b.parent]
        eb.append(e)
    bpy.ops.object.mode_set(mode="OBJECT")

    groups = [ob.vertex_groups.new(name=b.name) for b in model.bones]
    for i in range(len(v)):
        for j, w in zip(M["j"][i], M["w"][i]):
            if w > 0:
                groups[j].add([i], float(w), "REPLACE")
    ob.parent = rig
    ob.modifiers.new("rig", "ARMATURE").object = rig

    ad = rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for name, frames in clips.items():
        act = bpy.data.actions.new(name)
        ad.action = act
        R = np.array([C @ f.R @ C for f in frames])
        T = np.array([f.T @ C.T for f in frames])
        S = np.array([f.S for f in frames])
        for i, b in enumerate(model.bones):
            pb = rig.pose.bones[b.name]
            chans = []
            if np.abs(R[:, i] - np.eye(3)).max() > 1e-5 or i == 0:
                q, prev = [], None
                for r in R[:, i]:
                    qq = Matrix(r.tolist()).to_quaternion()
                    if prev is not None and prev.dot(qq) < 0:
                        qq.negate()
                    q.append(tuple(qq)); prev = qq
                chans.append(("rotation_quaternion", np.array(q)))
            if np.abs(T[:, i]).max() > 1e-6:
                chans.append(("location", T[:, i]))
            if np.abs(S[:, i] - 1).max() > 1e-5:
                chans.append(("scale", np.repeat(S[:, i, None], 3, 1)))
            for path, vals in chans:
                for k in range(vals.shape[1]):
                    fc = act.fcurve_ensure_for_datablock(rig, f'pose.bones["{b.name}"].{path}', index=k)
                    fc.keyframe_points.add(len(vals))
                    fc.keyframe_points.foreach_set("co", np.stack([np.arange(len(vals)), vals[:, k]], 1).ravel())
                    fc.keyframe_points.foreach_set("interpolation", [1] * len(vals))
                    fc.update()
        tr = ad.nla_tracks.new(); tr.name = name
        st = tr.strips.new(name, 0, act)
        tr.mute = True
        ad.action = None
    return ob, rig


def export(model, M, clips, extras, path, blend=None):
    tmp = tempfile.mkdtemp()
    from .bake import encode
    tex = os.path.join(tmp, model.name + ".jpg")
    open(tex, "wb").write(encode(M["img"]))
    ob, rig = build_scene(model, M, clips, tex)
    rig["td"] = json.dumps(extras)
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend))
    for tr in rig.animation_data.nla_tracks:
        tr.mute = False
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_extras=True, export_attributes=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True,
                              export_image_format="AUTO", export_def_bones=False, export_skins=True, export_yup=True,
                              export_anim_single_armature=True, export_reset_pose_bones=True, export_rest_position_armature=True)
    compact(path)


CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def compact(path):
    """Shrink an exported file: drop channels that never leave the rest
    pose, share key times, and store small attributes in fewer bytes."""
    raw = open(path, "rb").read()
    jl = struct.unpack_from("<I", raw, 12)[0]
    J = json.loads(raw[20:20 + jl])
    B = raw[28 + jl:]

    def view(i):
        v = J["bufferViews"][i]; o = v.get("byteOffset", 0)
        return B[o:o + v["byteLength"]]

    def get(i):
        a = J["accessors"][i]
        return np.frombuffer(view(a["bufferView"]), CT[a["componentType"]], a["count"] * NC[a["type"]], a.get("byteOffset", 0)).reshape(a["count"], -1)

    blob, views, accs, seen = bytearray(), [], [], {}

    def put_view(data, target=None):
        key = (bytes(data), target)
        if key in seen:
            return seen[key]
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target:
            v["target"] = target
        blob.extend(data); views.append(v); seen[key] = len(views) - 1
        return seen[key]

    def put(arr, ctype, typ, target=None, normalized=False, minmax=False):
        arr = np.ascontiguousarray(np.asarray(arr).astype(CT[ctype]).reshape(len(arr), -1))
        a = {"bufferView": put_view(arr.tobytes(), target), "componentType": ctype, "count": len(arr), "type": typ}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1

    for im in J.get("images", []):
        im["bufferView"] = put_view(view(im["bufferView"]))
    weld = any('"tower": true' in n.get("extras", {}).get("td", "") for n in J["nodes"])
    for me in J["meshes"]:
        for pr in me["primitives"]:
            A = pr["attributes"]
            if weld:
                # built solids repeat every corner; share the identical ones
                cols = [get(A[k]) for k in sorted(A)]
                key = np.round(np.hstack(cols).astype(np.float64), 4)
                _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
                cache = {A[k]: c[first] for k, c in zip(sorted(A), cols)}
                cache[pr["indices"]] = inv.reshape(-1)[get(pr["indices"]).ravel()].reshape(-1, 1)
                get0, get = get, (lambda i: cache[i] if i in cache else get0(i))
            out = {"POSITION": put(get(A["POSITION"]), 5126, "VEC3", 34962, minmax=True)}
            n = np.zeros((len(get(A["NORMAL"])), 4)); n[:, :3] = get(A["NORMAL"])
            out["NORMAL"] = put(np.round(n * 127), 5120, "VEC3", 34962, True)
            views[accs[out["NORMAL"]]["bufferView"]]["byteStride"] = 4
            out["TEXCOORD_0"] = put(np.round(np.clip(get(A["TEXCOORD_0"]), 0, 1) * 65535), 5123, "VEC2", 34962, True)
            out["JOINTS_0"] = put(get(A["JOINTS_0"]), 5121, "VEC4", 34962)
            w = get(A["WEIGHTS_0"]); q = np.round(w * 255).astype(int)
            q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)
            out["WEIGHTS_0"] = put(q, 5121, "VEC4", 34962, True)
            if "_FINISH" in A:
                f = np.zeros((len(w), 4)); f[:, :3] = get(A["_FINISH"])
                out["_FINISH"] = put(np.round(np.clip(f, 0, 1) * 255), 5121, "VEC4", 34962, True)
            pr["attributes"] = out
            idx = get(pr["indices"]).ravel()
            pr["indices"] = put(idx, 5123 if idx.max() < 65535 else 5125, "SCALAR", 34963)
    for sk in J["skins"]:
        sk["inverseBindMatrices"] = put(get(sk["inverseBindMatrices"]), 5126, "MAT4")
    rest = {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}
    for an in J.get("animations", []):
        chans, samps = [], []
        end = max(float(get(s["input"]).max()) for s in an["samplers"])
        for ch in an["channels"]:
            s = an["samplers"][ch["sampler"]]
            t, v = get(s["input"]).ravel(), get(s["output"])
            path_ = ch["target"]["path"]
            r = np.array(J["nodes"][ch["target"]["node"]].get(path_, rest[path_]))
            if np.abs(v - r).max() < 1e-4:
                continue
            if np.abs(v - v[0]).max() < 1e-4:
                t, v = np.array([0, end], np.float32), v[[0, 0]]
            if path_ == "rotation":
                o = put(np.round(v / np.linalg.norm(v, axis=1, keepdims=True) * 32767), 5122, "VEC4", normalized=True)
            else:
                o = put(v, 5126, "VEC3")
            samps.append({"input": put(t, 5126, "SCALAR", minmax=True), "output": o, "interpolation": "LINEAR"})
            chans.append({"sampler": len(samps) - 1, "target": ch["target"]})
        if not chans:
            j = J["skins"][0]["joints"][0]
            q = J["nodes"][j].get("rotation", rest["rotation"])
            samps.append({"input": put([0, end], 5126, "SCALAR", minmax=True), "output": put([q] * 2, 5126, "VEC4"), "interpolation": "LINEAR"})
            chans.append({"sampler": 0, "target": {"node": j, "path": "rotation"}})
        an["channels"], an["samplers"] = chans, samps
    J["extensionsUsed"] = sorted(set(J.get("extensionsUsed", [])) | {"KHR_mesh_quantization"})
    J["extensionsRequired"] = sorted(set(J.get("extensionsRequired", [])) | {"KHR_mesh_quantization"})
    while len(blob) % 4:
        blob.append(0)
    J["bufferViews"], J["accessors"], J["buffers"] = views, accs, [{"byteLength": len(blob)}]
    js = json.dumps(J, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
