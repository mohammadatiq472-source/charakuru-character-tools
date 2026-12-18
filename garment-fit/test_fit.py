"""Run in a separate Blender background process, factory settings."""
import bpy
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from garment_fit import run

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.armature_add()
rig = bpy.context.object
rig.data.bones[0].name = "hip"
bpy.ops.object.mode_set(mode="EDIT")
b = rig.data.edit_bones.new("spine")
b.head, b.tail = (0, 0, 1), (0, 0, 2)
bpy.ops.object.mode_set(mode="OBJECT")


def mesh(name, points, faces):
    m = bpy.data.meshes.new(name)
    m.from_pydata(points, [], faces)
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


body = mesh("Source", [(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [(0,1,2),(0,2,3)])
body.modifiers.new("Body", "ARMATURE").object = rig
body.vertex_groups.new(name="hip").add([0,1],1,"REPLACE")
body.vertex_groups.new(name="spine").add([2,3],1,"REPLACE")
body.vertex_groups.new(name="trunk").add([0,1,2,3],1,"REPLACE")
points = [(.2,.2,.02),(.6,.4,.02),(.4,.7,.02),(.5,.5,.06)]
cases = ["shirt", "loose sleeve", "waistband", "skirt", "brooch", "outer layer"]
for case in cases:
    cloth = mesh(case, points, [(0,1,2),(1,3,2)])
    cloth.scale.z = .8
    cloth.vertex_groups.new(name="fixed").add([3],1,"REPLACE")
    cloth.vertex_groups.new(name="hip").add([3],.75,"REPLACE")
    zone = dict(group="*", source="trunk", max_distance_mm=60)
    if case in ["shirt","waistband","outer layer"]:
        zone.update(mode="fit", gap_mm=10 if case!="outer layer" else 14, max_move_mm=5)
    if case=="brooch":
        zone.update(mode="rigid", anchor=1)
    if case=="skirt":
        zone.update(smooth=2)
    cfg = dict(body="Source", garment=case, protect=["fixed"], zones=[zone])
    before = len(bpy.data.objects)
    report, none = run(cfg)
    assert none is None and len(bpy.data.objects)==before and report["rejected"]==0
    report, out = run(cfg, True)
    assert out.data != cloth.data and out.find_armature()==rig
    assert out.vertex_groups["hip"].weight(3)==.75
    for i in range(3):
        a,b = [out.vertex_groups[k].weight(i) for k in ["hip","spine"]]
        assert abs(a+b-1)<1e-5
        if case!="skirt":
            assert abs(b-(.4 if case=="brooch" else points[i][1]))<1e-5
        z = (out.matrix_world @ out.data.vertices[i].co).z
        expected = .014 if case=="outer layer" else .011 if zone.get("mode")=="fit" else .016
        assert abs(z-expected)<1e-5, (case,z)
    assert all((v.co-Vector(p)).length<1e-6 for v,p in zip(cloth.data.vertices,points))
    assert (out.data.vertices[3].co-cloth.data.vertices[3].co).length==0
    print("PASS",case)

for zones in [[zone,zone],[dict(zone,max_distance_mm=1)],[dict(zone,bones=["missing"])]]:
    before = len(bpy.data.objects)
    try:
        run(dict(cfg,zones=zones),True)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid request accepted")
    assert len(bpy.data.objects)==before
rig.pose.bones["spine"].location.x=.1
bpy.context.view_layer.update()
for name, expected in [("outer layer_fit",.22),("brooch_fit",.24)]:
    posed = bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert abs(posed.data.vertices[0].co.x-expected)<1e-5
print("PASS posed candidates and rejection paths")
