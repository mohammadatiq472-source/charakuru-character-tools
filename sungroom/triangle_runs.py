"""Map annotated source triangles to final primitive order. Pure Python, no I/O."""
from operator import index
def pack_runs(source_per_triangle, marked_sources):
    """Allow a source polygon to map to multiple output triangles."""
    marked = {index(i) for i in marked_sources}
    if any(i < 0 for i in marked):
        raise ValueError("negative source polygon")
    runs, found = [], set()
    for t, value in enumerate(source_per_triangle):
        source = index(value)
        if source < 0:
            raise ValueError("negative source polygon")
        if source not in marked:
            continue
        found.add(source)
        if runs and sum(runs[-1]) == t:
            runs[-1][1] += 1
        else:
            runs.append([t, 1])
    if found != marked:
        raise ValueError("marked polygons missing in final primitive")
    return runs

def expand_runs(runs, triangle_count):
    count = index(triangle_count)
    if count < 0:
        raise ValueError("negative triangle count")
    mask = bytearray(count)
    previous = 0
    for segment in runs:
        first, size = map(index, segment)
        if first < previous or size <= 0 or first + size > count:
            raise ValueError("out-of-order, overlapping, empty or out-of-bounds run")
        mask[first:first+size] = bytes([1]) * size
        previous = first + size
    return mask

if __name__ == "__main__":
    order = [14, 3, 3, 1, 2, 15, 7]
    runs = pack_runs(order, {3, 2, 15})
    assert runs == [[1, 2], [4, 2]]
    assert list(expand_runs(runs, len(order))) == [0,1,1,0,1,1,0]
    for bad in ([[1, 1], [1, 2]], [[2, 0]], [[-1, 1]], [[6, 2]]):
        try:
            expand_runs(bad, len(order))
        except ValueError:
            continue
        raise AssertionError("invalid run accepted")
    print("SUNGROOM_RUNS_PASS")
