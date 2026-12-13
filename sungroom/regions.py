"""Multi-region face marking for SunGroom.

Pure Python, no I/O. Maps annotated source polygons of one exported mesh to
final primitive triangle runs for several named, non-overlapping regions at
once. Selection and expansion delegate to ``triangle_runs`` so a single source
polygon that maps to multiple output triangles keeps working unchanged.

The public entry points are :func:`pack_regions` and :func:`validate_regions`.
"""
from operator import index

try:
    from triangle_runs import expand_runs, pack_runs
except ImportError:  # imported as a package member instead of a flat module
    from .triangle_runs import expand_runs, pack_runs

__all__ = ["pack_regions", "validate_regions"]


def _face_id(value, where):
    """Return ``value`` as a non-negative integer source polygon number."""
    if isinstance(value, bool):
        raise ValueError(f"boolean is not a source polygon number ({where})")
    try:
        face = index(value)
    except TypeError:
        raise ValueError(
            f"source polygon number must be an integer ({where})"
        ) from None
    if face < 0:
        raise ValueError(f"negative source polygon number ({where})")
    return face


def _check_name(name):
    if not isinstance(name, str):
        raise ValueError(f"region name must be str, got {type(name).__name__}")
    if not name.strip():
        raise ValueError("region name must be non-empty")
    return name


def _region_faces(name, faces):
    """Coerce a region's face collection into a set of source polygon numbers."""
    if isinstance(faces, (str, bytes, bytearray)):
        raise ValueError(
            f"region {name!r} faces must be an iterable of integers, "
            f"not {type(faces).__name__}"
        )
    try:
        iterator = iter(faces)
    except TypeError:
        raise ValueError(f"region {name!r} faces are not iterable") from None
    return {_face_id(value, f"region {name!r}") for value in iterator}


def _triangle_count(value):
    if isinstance(value, bool):
        raise ValueError("triangle_count must be an integer, not bool")
    try:
        count = index(value)
    except TypeError:
        raise ValueError("triangle_count must be an integer") from None
    if count < 0:
        raise ValueError("triangle_count must be non-negative")
    return count


def _run_mask(label, runs, triangle_count):
    """Validate one run list and return its per-triangle byte mask."""
    if not isinstance(runs, (list, tuple)):
        raise ValueError(f"runs for {label} must be a list")
    clean = []
    for segment in runs:
        if not isinstance(segment, (list, tuple)) or len(segment) != 2:
            raise ValueError(f"each run for {label} must be a [first, size] pair")
        first, size = segment
        if isinstance(first, bool) or isinstance(size, bool):
            raise ValueError(f"run values for {label} must be integers, not bool")
        try:
            clean.append([index(first), index(size)])
        except TypeError:
            raise ValueError(
                f"run values for {label} must be integers"
            ) from None
    try:
        return expand_runs(clean, triangle_count)
    except ValueError as exc:
        raise ValueError(f"invalid runs for {label}: {exc}") from None


def pack_regions(source_per_triangle, regions):
    """Pack several named source-polygon selections into triangle runs.

    ``source_per_triangle`` maps each final output triangle to its source
    polygon number. ``regions`` maps a region name to an iterable of
    non-negative source polygon numbers.

    Every listed source polygon must exist in ``source_per_triangle`` (a
    silently dropped source raises), and no source polygon may be assigned to
    two regions (cross-region overlap raises). Regions and their faces must be
    non-empty.

    Returns ``{"runs": union_runs, "regions": {name: runs}}`` where each run is
    the compact ``[first_triangle, triangle_count]`` pair produced by
    :func:`triangle_runs.pack_runs`.
    """
    if not isinstance(regions, dict):
        raise ValueError(f"regions must be a dict, got {type(regions).__name__}")
    if not regions:
        raise ValueError("regions must contain at least one named region")

    # Freeze once: export adapters may yield the primitive order lazily.
    if isinstance(source_per_triangle, (str, bytes, bytearray)):
        raise ValueError('expected source polygon indices')
    source_per_triangle = tuple(_face_id(i, 'primitive') for i in source_per_triangle)
    packed = {}
    owner = {}
    for name, faces in regions.items():
        _check_name(name)
        faces = _region_faces(name, faces)
        if not faces:
            raise ValueError(f"region {name!r} selects no source polygons")
        for face in faces:
            previous = owner.get(face)
            if previous is not None and previous != name:
                raise ValueError(
                    f"source polygon {face} assigned to both "
                    f"{previous!r} and {name!r}"
                )
            owner[face] = name
        packed[name] = faces

    region_runs = {}
    for name, faces in packed.items():
        region_runs[name] = pack_runs(source_per_triangle, faces)
    union_runs = pack_runs(source_per_triangle, set(owner))
    return {"runs": union_runs, "regions": region_runs}


def validate_regions(payload, triangle_count):
    """Strictly validate a packed multi-region payload.

    Checks structure and value types, non-empty region names, that every run
    stays in ``[0, triangle_count)`` in order, that no region is empty, that
    regions do not overlap per triangle, and that the union runs equal the
    per-triangle union of the region runs. Returns ``True`` on success and
    raises ``ValueError`` with a specific message otherwise.
    """
    count = _triangle_count(triangle_count)
    if not isinstance(payload, dict):
        raise ValueError(f"payload must be a dict, got {type(payload).__name__}")
    if "runs" not in payload or "regions" not in payload:
        raise ValueError("payload must contain 'runs' and 'regions'")

    regions = payload["regions"]
    if not isinstance(regions, dict):
        raise ValueError(
            f"payload['regions'] must be a dict, got {type(regions).__name__}"
        )
    if not regions:
        raise ValueError("payload['regions'] must contain at least one region")

    union_mask = _run_mask("union", payload["runs"], count)

    combined = bytearray(count)
    for name, runs in regions.items():
        _check_name(name)
        mask = _run_mask(f"region {name!r}", runs, count)
        if not any(mask):
            raise ValueError(f"region {name!r} is empty")
        for triangle, marked in enumerate(mask):
            if not marked:
                continue
            if combined[triangle]:
                raise ValueError(
                    f"regions overlap at triangle {triangle} (region {name!r})"
                )
            combined[triangle] = 1

    for triangle in range(count):
        if combined[triangle] != union_mask[triangle]:
            raise ValueError(
                f"union mismatch at triangle {triangle}: "
                f"union={union_mask[triangle]}, regions={combined[triangle]}"
            )
    return True
