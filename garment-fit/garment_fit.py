"""Blender garment fitting. All geometry queries use world-space rest coordinates."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc


def group(obj, name):
    g = obj.vertex_groups.get(name)
    if not g:
        raise ValueError(f"Missing group {obj.name}/{name}")
    return {v.index for v in obj.data.vertices
            if any(x.group == g.index and x.weight > 0 for x in v.groups)}


def members(obj, name):
    return set(range(len(obj.data.vertices))) if name == "*" else group(obj, name)


def normalize(weights):
    pairs = sorted(((k, v) for k, v in weights.items() if v > 1e-7),
                   key=lambda kv: (-kv[1], kv[0]))[:4]
    total = sum(v for _, v in pairs)
    return {k: v / total for k, v in pairs}


def mix(items):
    out = {}
    for weights, factor in items:
        for k, v in weights.items():
            out[k] = out.get(k, 0) + factor * v
    return normalize(out)


def surface(obj, mask, allowed):
    me = obj.data
    me.calc_loop_triangles()
    ids = members(obj, mask)
    tris = [tuple(t.vertices) for t in me.loop_triangles if all(i in ids for i in t.vertices)]
    if not tris:
        raise ValueError(f"No whole triangles in {mask}")
    points = [obj.matrix_world @ v.co for v in me.vertices]
    weights = [{obj.vertex_groups[g.group].name: g.weight for g in v.groups
                if obj.vertex_groups[g.group].name in allowed and g.weight > 0}
               for v in me.vertices]
    tree = BVHTree.FromPolygons(points, tris, all_triangles=True)

    def sample(p):
        hit, normal, index, distance = tree.find_nearest(p)
        if index is None or normal.length < .99:
            raise ValueError("Invalid source triangle")
        tri = tris[index]
        factors = poly_3d_calc([points[i] for i in tri], hit)
        w = mix((weights[i], max(0., f)) for i, f in zip(tri, factors))
        return w, distance, (p - hit).dot(normal), normal
    return sample


def run(cfg, apply=False):
    """Return (report, new object or None). Never edit the source objects."""
    if bpy.context.mode != "OBJECT":
        raise ValueError("Switch to Object mode")
    bpy.context.view_layer.update()
    body, cloth = [bpy.context.scene.objects[cfg[k]] for k in ("body", "garment")]
    if body == cloth or any(o.type != "MESH" or o.matrix_world.to_3x3().determinant() <= 0
                            for o in (body, cloth)):
        raise ValueError("Use separate meshes with positive, nonsingular world transforms")
    if set(cfg) - {"body", "garment", "zones", "protect"} or not cfg["zones"]:
        raise ValueError("Check config keys and zones")
    rig = body.find_armature()
    if not rig:
        raise ValueError("Body needs an armature")
    if rig.data.pose_position != "REST" and any(
            any(abs(b.matrix[i][j] - b.bone.matrix_local[i][j]) > 1e-4
                for i in range(4) for j in range(4)) for b in rig.pose.bones):
        raise ValueError("Put the rig in rest position first")
    for o in (body, cloth):
        arms = [m for m in o.modifiers if m.type == "ARMATURE"]
        if (len(arms) > 1 or any(m.object != rig or not m.use_vertex_groups or
                m.use_bone_envelopes or m.vertex_group or not m.show_viewport for m in arms)
                or any(m.type != "ARMATURE" and m.show_viewport for m in o.modifiers)
                or o.find_armature() not in (None, rig)):
            raise ValueError(f"Unsupported modifier stack on {o.name}")
        if o.data.shape_keys and any(abs(k.value) > 1e-6 for k in o.data.shape_keys.key_blocks[1:]):
            raise ValueError("Zero shape keys first")
    scale = bpy.context.scene.unit_settings.scale_length * 1000
    bones = {b.name for b in rig.data.bones if b.use_deform}
    locked = {g.name for g in cloth.vertex_groups if g.lock_weight} & bones
    if locked:
        raise ValueError(f"Locked deform groups: {sorted(locked)}")
    blocked = set()
    for name in cfg.get("protect", []):
        blocked.update(group(cloth, name))
    targets = {}
    offsets = {}
    notes = []
    bad = []
    inv = cloth.matrix_world.inverted().to_3x3()
    adjacency = [set() for _ in cloth.data.vertices]
    for e in cloth.data.edges:
        a, b = e.vertices
        adjacency[a].add(b)
        adjacency[b].add(a)
    for z in cfg["zones"]:
        if set(z) - {"group", "source", "bones", "mode", "max_distance_mm",
                     "gap_mm", "max_move_mm", "smooth", "anchor", "smooth_offset"}:
            raise ValueError("Unknown zone setting")
        ids = members(cloth, z["group"]) - blocked
        if not ids or ids.intersection(targets):
            raise ValueError("Zones must be nonempty and disjoint after protection")
        allowed = set(z.get("bones", bones))
        if not allowed or not allowed <= bones:
            raise ValueError("Check allowed deform bones")
        sample = surface(body, z.get("source", "*"), allowed)
        mode = z.get("mode", "weights")
        if mode not in ("weights", "fit", "rigid"):
            raise ValueError("Unknown mode")
        if mode == "fit" and cloth.data.shape_keys:
            raise ValueError("Fit a shape-key-free copy or use weights mode")
        limit = float(z["max_distance_mm"])
        move = float(z["max_move_mm"]) if mode == "fit" else 0.
        gap = float(z["gap_mm"]) if mode == "fit" else 0.
        steps = z.get("smooth", 0)
        if not (math.isfinite(limit) and limit > 0 and 0 <= move <= limit and
                0 <= gap <= limit and type(steps) is int and 0 <= steps <= 20):
            raise ValueError("Invalid distances or smoothing count")
        anchor = z.get("anchor")
        if mode == "rigid" and (type(anchor) is not int or anchor not in ids):
            raise ValueError("Rigid anchor must be a vertex in the zone")
        if mode != "fit" and ("gap_mm" in z or "max_move_mm" in z):
            raise ValueError("Only fit accepts displacement settings")
        if mode != "rigid" and "anchor" in z:
            raise ValueError("Only rigid accepts anchor")
        if mode == "rigid" and steps:
            raise ValueError("Rigid zones do not require smoothing")
        samples = []
        rigid_sample = sample(cloth.matrix_world @ cloth.data.vertices[anchor].co) if mode == "rigid" else None
        for i in sorted(ids):
            w, dist, signed, normal = rigid_sample or sample(cloth.matrix_world @ cloth.data.vertices[i].co)
            samples.append((dist * scale, signed * scale))
            if not w or dist * scale > limit:
                bad.append(i)
            targets[i] = w
            if mode == "fit":
                step = max(-move, min(move, gap - signed * scale))
                offsets[i] = inv @ (normal * (step / scale))
        for _ in range(steps):
            blended = {}
            for i in ids:
                near = adjacency[i] & ids
                if near:
                    blended[i] = mix([(targets[i], .5)] +
                                     [(targets[j], .5 / len(near)) for j in sorted(near)])
            targets.update(blended)
        passes = z.get("smooth_offset", 0)
        if type(passes) is not int or not 0 <= passes <= 30 or (passes and mode != "fit"):
            raise ValueError("smooth_offset requires fit mode and 0-30 passes")
        # Average displacement only. Preserve the original pleats and the move cap.
        for _ in range(passes):
            changes = {}
            for i in ids:
                near = sorted(adjacency[i] & ids)
                if near:
                    avg = sum((offsets[j] for j in near), offsets[i] * 0) / len(near)
                    changes[i] = offsets[i].lerp(avg, .65)
            offsets.update(changes)
        distances = sorted(x for x, _ in samples)
        notes.append(dict(group=z["group"], mode=mode, vertices=len(ids),
                          max_mm=distances[-1], median_mm=distances[len(ids)//2],
                          behind_normal=sum(y < 0 for _, y in samples)))
    outside = set(range(len(adjacency))) - targets.keys()
    unbound = sum(not any(cloth.vertex_groups[g.group].name in bones and g.weight > 0
                          for g in cloth.data.vertices[i].groups) for i in outside)
    report = dict(zones=notes, protected=len(blocked), untouched=len(outside),
                  untouched_without_deform=unbound, rejected=len(bad), first_rejected=bad[:20])
    if unbound and not any(m.type == "ARMATURE" for m in cloth.modifiers):
        report["warning"] = "New binding is partial. Finish untouched vertices before use."
    if not apply:
        return report, None
    if bad:
        raise ValueError(f"Review rejected samples before applying: {report}")
    copy = cloth.copy()
    try:
        copy.data = cloth.data.copy()
        copy.name = cloth.name + "_fit"
        for g in copy.vertex_groups:
            if g.name in bones:
                g.remove(list(targets))
        groups = {k: copy.vertex_groups.get(k) or copy.vertex_groups.new(name=k)
                  for k in sorted({bone for weights in targets.values() for bone in weights})}
        for i, w in targets.items():
            for k, value in w.items():
                groups[k].add([i], value, "REPLACE")
        for i, delta in offsets.items():
            copy.data.vertices[i].co += delta
        if not any(m.type == "ARMATURE" for m in copy.modifiers):
            copy.modifiers.new("Garment rig", "ARMATURE").object = rig
        copy.data.update()
        bpy.context.scene.collection.objects.link(copy)
    except Exception:
        bpy.data.objects.remove(copy, do_unlink=True)
        raise
    report["candidate"] = copy.name
    return report, copy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.out and (args.out.exists() or args.out.suffix.lower() != ".blend"):
        raise ValueError("Choose a NEW .blend path")
    report, obj = run(json.loads(args.config.read_text(encoding="utf-8")), bool(args.out))
    print(json.dumps(report, ensure_ascii=False))
    if obj:
        if bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()), copy=True) != {"FINISHED"}:
            raise RuntimeError("Save failed")


if __name__ == "__main__":
    main()
