"""Run with Blender in background using --factory-startup and --python-exit-code 1."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sungroom_core import build_sungroom


def fixture(name):
    verts, faces = [], []
    for x in (-1, 1):
        start = len(verts)
        for j in range(5):
            verts.extend([(x + d, 0, 1 - j / 4) for d in (-0.1, 0.1)])
        for i in range(start, start + 8, 2):
            faces.append((i, i + 1, i + 3, i + 2))
    # A nearby accessory belongs to neither selected strand.
    verts.extend([(-1, 0.01, 0.45), (-1, 0.01, 0.55), (-0.9, 0.01, 0.5)])
    faces.append((20, 21, 22))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (2, 3, -1)
    obj.scale = (1, 2, 3)
    obj.rotation_euler.z = 0.5
    obj.modifiers.new("Existing", "ARMATURE")
    for i, group in enumerate(("left", "right", "accessory")):
        obj.vertex_groups.new(name=group).add(list(range(i * 10, min(23, i * 10 + 10))),
                                             1.0, "REPLACE")
    ids = [31] * 10 + [7] * 10 + [88] * 3
    mesh.attributes.new("sections", "INT", "POINT").data.foreach_set("value", ids)
    if name == "groups":
        selection = dict(vertex_group_names=("left", "right"))
    elif name == "attribute":
        selection = dict(strand_id_attribute="sections", include_ids=(31, 7))
    else:
        selection = dict(strand_ids=dict(enumerate(ids[:20])))
    result = build_sungroom(obj, steps=3, **selection)
    assert result.target_object == obj and obj.data == mesh
    assert obj.modifiers[0] == result.modifier and obj.modifiers[1].name == "Existing"
    assert [v.value for v in mesh.attributes["sections"].data] == ids
    assert [v.value for v in mesh.attributes["sg_bound"].data] == [True] * 20 + [False] * 3
    assert result.guide_object.type == "CURVES" and len(result.guide_object.data.curves) == 2
    try:
        build_sungroom(obj, **selection)
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate binding accepted")
    return name, result.guide_object.name, [tuple(v.co) for v in mesh.vertices]


def evaluated(obj):
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(mesh.vertices) == 23 and len(mesh.polygons) == 9
    assert all(tuple(a.vertices) == tuple(b.vertices)
               for a, b in zip(mesh.polygons, obj.data.polygons))
    return [v.co.copy() for v in mesh.vertices]


def check(name, guide_name, original):
    obj = bpy.data.objects[name]
    curves = bpy.data.objects[guide_name].data
    before = evaluated(obj)
    assert [tuple(v) for v in before] == original, "Rest pose changed"
    lock = 0 if name == "groups" else 31
    keys = [v.value for v in curves.attributes["lock_id"].data]
    assert keys == ([0, 1] if name == "groups" else [7, 31])
    curve = curves.curves[keys.index(lock)]
    curve.points[1].position.y += 0.25
    curves.update_tag()
    after = evaluated(obj)
    delta = [a - b for a, b in zip(after, before)]
    profile = [0, 0.125, 0.25, 0.125, 0]
    for i, d in enumerate(delta):
        expected = profile[i // 2] if i < 10 else 0
        assert (d - Vector((0, expected, 0))).length < 1e-6, (name, i, tuple(d))
    assert after[10:] == before[10:]
    assert [tuple(v.co) for v in obj.data.vertices] == original
    print(f"{name} lock={lock} max_displacement(target,other,accessory)=",
          [max(v.length for v in section) for section in (delta[:10], delta[10:20], delta[20:])])


def main():
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Use a fresh background Blender with --factory-startup")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fixtures = [fixture(name) for name in ("groups", "attribute", "mapping")]
    with TemporaryDirectory(prefix="sungroom-", dir=bpy.app.tempdir) as tmp:
        path = Path(tmp) / "synthetic.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True, relative_remap=False)
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        assert Path(bpy.data.filepath) == path
        for case in fixtures:
            check(*case)
    assert not path.exists()
    print("SUNGROOM_SMOKE_PASS reopen=1 cases=3 temporary_blend_removed=1")


if __name__ == "__main__":
    main()
