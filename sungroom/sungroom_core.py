"""SunGroom: bind selected vertices of an existing mesh to editable Hair Curves."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from math import exp, isfinite
from operator import index

import bpy
from mathutils import Vector


@dataclass(frozen=True)
class GroomResult:
    target_object: bpy.types.Object
    guide_object: bpy.types.Object
    modifier: bpy.types.Modifier
    selected_strand_ids: tuple[int, ...]


# Point attributes owned by this binding. Never reuse existing names.
_FIELDS = {"sg_a": "INT", "sg_b": "INT", "sg_mix": "FLOAT",
           "sg_bound": "BOOLEAN", "sg_lock": "INT"}


def resolve_strand_ids(obj, *, vertex_group_names=None, strand_id_attribute=None,
                       strand_ids=None, threshold=0.5):
    """Exactly one selection source. Negative IDs denote unbound vertices."""
    if sum(x is not None for x in (vertex_group_names, strand_id_attribute, strand_ids)) != 1:
        raise ValueError("Supply exactly one strand selection source")
    mesh = obj.data
    count = len(mesh.vertices)
    if strand_id_attribute is not None:
        attr = mesh.attributes.get(strand_id_attribute)
        if attr is None or (attr.domain, attr.data_type) != ("POINT", "INT"):
            raise ValueError("Expected an INT POINT attribute")
        return [item.value for item in attr.data]
    result = [-1] * count
    if vertex_group_names is not None:
        if isinstance(vertex_group_names, str) or not 0 < threshold <= 1:
            raise ValueError("Provide a sequence of names and a threshold in (0, 1]")
        groups = {}
        for lock, name in enumerate(vertex_group_names):
            group = obj.vertex_groups.get(name)
            if group is None or group.index in groups:
                raise ValueError(f"Missing or duplicate vertex group: {name}")
            groups[group.index] = lock
        for v in mesh.vertices:
            # Strongest selected group wins, ties use input order.
            matches = [(-g.weight, groups[g.group]) for g in v.groups
                       if g.group in groups and g.weight >= threshold]
            if matches:
                result[v.index] = min(matches)[1]
    elif isinstance(strand_ids, Mapping):
        for i, lock in strand_ids.items():
            if not 0 <= index(i) < count:
                raise IndexError(f"Vertex outside mesh: {i}")
            result[index(i)] = index(lock)
    else:
        result = [index(x) for x in strand_ids]
        if len(result) != count:
            raise ValueError("Expected one integer per vertex")
    return result


def _fit(mesh, ids, steps, axis):
    groups = defaultdict(list)
    for i, lock in enumerate(ids):
        if lock >= 0:
            if lock > 2147483647:
                raise ValueError("Strand IDs must fit signed INT attributes")
            groups[lock].append(i)
    if not groups:
        raise ValueError("No selected vertices")
    fields = {key: [0] * len(ids) for key in _FIELDS}
    fields["sg_lock"] = [max(-1, k) for k in ids]
    fields["sg_bound"] = [k >= 0 for k in ids]
    points = []
    locks = tuple(sorted(groups))
    for lock in locks:
        indices = groups[lock]
        coords = [mesh.vertices[i].co.copy() for i in indices]
        direction = axis
        if direction is None:
            spans = [max(p[d] for p in coords) - min(p[d] for p in coords)
                     for d in range(3)]
            direction = Vector((0, 0, 0))
            direction[spans.index(max(spans))] = -1
        projected = [p.dot(direction) for p in coords]
        start = min(projected)
        length = max(projected) - start
        if length <= 0 or not isfinite(length):
            raise ValueError(f"Strand {lock} has no extent along the guide axis")
        params = [(v - start) / length * (steps - 1) for v in projected]
        for i, t in zip(indices, params):
            lo = min(int(t), steps - 2)
            fields["sg_a"][i] = len(points) + lo
            fields["sg_b"][i] = len(points) + lo + 1
            fields["sg_mix"][i] = t - lo
        # Gaussian cross-section centroid constrained to the sampling plane.
        for j in range(steps):
            weights = [exp(-0.5 * ((t - j) / 0.85) ** 2) for t in params]
            if sum(weights) < 1e-12:
                center = coords[min(range(len(params)), key=lambda k: abs(params[k] - j))]
            else:
                center = sum((p * w for p, w in zip(coords, weights)), Vector()) / sum(weights)
            plane = start + length * j / (steps - 1)
            points.append(center + direction * (plane - center.dot(direction)))
    return locks, points, fields


def _wire(tree, guide):
    for mode in ("INPUT", "OUTPUT"):
        tree.interface.new_socket(name="Geometry", in_out=mode, socket_type="NodeSocketGeometry")
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new(kind)
        n.location = x, y
        return n

    def field(name, kind, x, y):
        n = node("GeometryNodeInputNamedAttribute", x, y)
        n.data_type = kind
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]

    def vector(op, a, b, x, y):
        n = node("ShaderNodeVectorMath", x, y)
        n.operation = op
        link(a, n.inputs[0])
        link(b, n.inputs["Scale" if op == "SCALE" else 1])
        return n.outputs["Vector"]

    info = node("GeometryNodeObjectInfo", -1050, 420)
    info.transform_space = "ORIGINAL"
    info.inputs["Object"].default_value = guide
    pos = node("GeometryNodeInputPosition", -1260, 40)
    delta = vector("SUBTRACT", pos.outputs[0], field("sg_rest", "FLOAT_VECTOR", -1260, -80),
                   -1040, 40)

    def sample(key, y):
        n = node("GeometryNodeSampleIndex", -580, y)
        n.data_type = "FLOAT_VECTOR"
        n.domain = "POINT"
        n.clamp = False
        link(info.outputs["Geometry"], n.inputs["Geometry"])
        link(delta, n.inputs["Value"])
        link(field(key, "INT", -810, y - 90), n.inputs["Index"])
        return n.outputs["Value"]

    a = sample("sg_a", 380)
    b = sample("sg_b", 10)
    segment = vector("SUBTRACT", b, a, -350, 80)
    part = vector("SCALE", segment, field("sg_mix", "FLOAT", -350, -140), -130, 80)
    offset = vector("ADD", a, part, 90, 230)
    move = node("GeometryNodeSetPosition", 540, 460)
    link(node("NodeGroupInput", 300, 500).outputs[0], move.inputs["Geometry"])
    link(field("sg_bound", "BOOLEAN", 300, 280), move.inputs["Selection"])
    link(offset, move.inputs["Offset"])
    link(move.outputs[0], node("NodeGroupOutput", 770, 460).inputs[0])


def build_sungroom(source_object, *, vertex_group_names=None, strand_id_attribute=None,
                   strand_ids=None, threshold=0.5, steps=8, axis=None, include_ids=None):
    """Bind in place in Object mode. Axis points from root to tip in local space."""
    obj = source_object
    if obj.type != "MESH" or obj.mode != "OBJECT" or not obj.users_collection:
        raise ValueError("Expected a linked mesh object in Object mode")
    mesh = obj.data
    if mesh.users > 1 or not mesh.is_editable or not obj.is_editable:
        raise ValueError("Use a local, editable, single-user mesh")
    if any(mesh.attributes.get(k) or obj.vertex_groups.get(k) for k in _FIELDS):
        raise ValueError("SunGroom binding already present or attribute name conflict")
    if not 2 <= index(steps) <= 256:
        raise ValueError("Expected 2 to 256 points per guide")
    if axis is not None:
        axis = Vector(axis)
        if len(axis) != 3 or not isfinite(axis.length) or axis.length == 0:
            raise ValueError("Expected a nonzero 3D axis")
        axis.normalize()
    ids = resolve_strand_ids(obj, vertex_group_names=vertex_group_names,
                             strand_id_attribute=strand_id_attribute,
                             strand_ids=strand_ids, threshold=threshold)
    if include_ids is not None:
        allowed = {index(k) for k in include_ids}
        ids = [k if k in allowed else -1 for k in ids]
    locks, points, fields = _fit(mesh, ids, steps, axis)
    curves = bpy.data.hair_curves.new("SunGroom Guides")
    guide = tree = mod = None
    added = []
    try:
        guide = bpy.data.objects.new(obj.name + " • SunGroom", curves)
        obj.users_collection[0].objects.link(guide)
        guide.parent = obj
        guide.hide_render = True
        guide.show_in_front = True
        guide.display_type = "WIRE"
        curves.add_curves([steps] * len(locks))
        flat = [x for p in points for x in p]
        curves.position_data.foreach_set("vector", flat)
        curves.attributes.new("sg_rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", flat)
        curves.attributes.new("lock_id", "INT", "CURVE").data.foreach_set("value", locks)
        curves.update_tag()
        for key, kind in _FIELDS.items():
            attr = mesh.attributes.new(key, kind, "POINT")
            added.append(attr.name)
            attr.data.foreach_set("value", fields[key])
        mesh.update()
        tree = bpy.data.node_groups.new("SunGroom | Guide offsets", "GeometryNodeTree")
        _wire(tree, guide)
        mod = obj.modifiers.new("SunGroom | Comb", "NODES")
        mod.node_group = tree
        obj.modifiers.move(len(obj.modifiers) - 1, 0)
        bpy.context.view_layer.update()
        return GroomResult(obj, guide, mod, locks)
    except Exception:
        if mod is not None:
            obj.modifiers.remove(mod)
        if tree is not None:
            bpy.data.node_groups.remove(tree)
        for name in added:
            mesh.attributes.remove(mesh.attributes[name])
        if guide is not None:
            bpy.data.objects.remove(guide, do_unlink=True)
        bpy.data.hair_curves.remove(curves)
        raise
