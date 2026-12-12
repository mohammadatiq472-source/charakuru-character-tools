"""Export pre-fitted, already skinned Blender pieces in one rig's bind space.

Run in Blender Python. Geometry is the base mesh without modifiers. Host
coordinates must match (X, Z, -Y) in metres. Material IDs are palette slots.
"""
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def pack_wardrobe(profile, rig, names, pieces, *, visible_groups=None):
    """pieces maps IDs to Blender mesh objects. Masks use final triangle IDs."""
    if not profile or not names or len(set(names)) != len(names):
        raise ValueError("Supply a profile ID and unique joint names")
    if any(name not in rig.data.bones for name in names):
        raise ValueError("Joint missing from rig")
    keys = {name: i for i, name in enumerate(names)}
    result = {"profile": profile, "skeleton": list(names), "pieces": {}}
    for name, obj in pieces.items():
        if obj.type != 'MESH' or obj.find_armature() != rig:
            raise ValueError(f"{name} must use the target armature")
        mask = (visible_groups or {}).get(name)
        if mask and mask not in obj.vertex_groups:
            raise ValueError(f"Visibility group missing for {name}")
        mesh = obj.data
        mesh.calc_loop_triangles()
        if not mesh.loop_triangles:
            raise ValueError(f"No triangles on {name}")
        p, f, j, w, m, covered, visible = [], [], [], [], [], [], []
        for v in mesh.vertices:
            x, y, z = obj.matrix_world @ v.co
            p.extend(round(c, 7) for c in (x, z, -y))
            raw = {obj.vertex_groups[g.group].name: g.weight for g in v.groups}
            for group, weight in raw.items():
                if weight > 1e-7 and group in rig.data.bones and group not in keys:
                    raise ValueError(f"{name} has an unmapped joint {group}")
            row = sorted(((keys[k], a) for k, a in raw.items()
                          if k in keys and a > 1e-7), key=lambda x: -x[1])[:4]
            total = sum(a for _, a in row)
            if not math.isfinite(total) or total < 1e-7:
                raise ValueError(f"Unbound vertex {v.index} in {name}")
            j.extend([i for i, _ in row] + [0] * (4-len(row)))
            w.extend([round(a/total, 7) for _, a in row] + [0] * (4-len(row)))
            visible.append(not mask or raw.get(mask, 0) > .5)
        for i, tri in enumerate(mesh.loop_triangles):
            f.extend(tri.vertices)
            m.append(tri.material_index)
            if not all(visible[k] for k in tri.vertices):
                covered.append(i)
        data = dict(p=p, f=f, j=j, w=w, m=m)
        if mask:
            data["covered"] = covered
        result["pieces"][name] = data
    return result


def save_pack(path, data):
    path = Path(path)
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(text.encode("utf-8"))
        tmp = Path(temp.name)
    try:
        if tmp.read_text(encoding="utf-8") != text:
            raise OSError("Wardrobe pack failed UTF-8 verification")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
