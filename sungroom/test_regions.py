"""Synthetic tests for sungroom/regions.py. No Blender, no assets, no I/O.

Run with a Python 3 interpreter: python sungroom/test_regions.py
Or inside Blender 5.2.4 with its bundled Python via the --python flag.
Prints SUNGROOM_REGIONS_PASS on success.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from regions import pack_regions, validate_regions
from triangle_runs import expand_runs


def expand(runs, count):
    return list(expand_runs(runs, count))


def expect_value_error(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError(f"expected ValueError from {getattr(fn, '__name__', fn)}")


def check_payload(payload, source_per_triangle, expected):
    assert validate_regions(payload, len(source_per_triangle)) is True
    assert set(payload) == {"runs", "regions"}
    assert payload["regions"] == expected["regions"], (
        f"region runs mismatch: {payload['regions']!r} != {expected['regions']!r}"
    )
    assert payload["runs"] == expected["runs"], (
        f"union runs mismatch: {payload['runs']!r} != {expected['runs']!r}"
    )


def test_single_region():
    source = [0, 0, 1, 1, 2, 2, 3, 3]
    payload = pack_regions(source, {"bundle": [0, 2]})
    check_payload(
        payload,
        source,
        {"runs": [[0, 2], [4, 2]], "regions": {"bundle": [[0, 2], [4, 2]]}},
    )
    assert expand(payload["runs"], len(source)) == [1, 1, 0, 0, 1, 1, 0, 0]


def test_multiple_regions_contiguous():
    source = [0, 0, 1, 1, 2, 2, 3, 3]
    payload = pack_regions(source, {"left": [0, 1], "right": [2, 3]})
    check_payload(
        payload,
        source,
        {"runs": [[0, 8]], "regions": {"left": [[0, 4]], "right": [[4, 4]]}},
    )
    union = expand(payload["runs"], len(source))
    per_region = [expand(runs, len(source)) for runs in payload["regions"].values()]
    combined = [1 if any(col) else 0 for col in zip(*per_region)]
    assert union == combined


def test_multiple_regions_interleaved():
    source = [1, 1, 2, 3, 3, 1, 2, 3]
    payload = pack_regions(source, {"a": [1], "b": [2, 3]})
    check_payload(
        payload,
        source,
        {
            "runs": [[0, 8]],
            "regions": {"a": [[0, 2], [5, 1]], "b": [[2, 3], [6, 2]]},
        },
    )
    assert expand(payload["regions"]["a"], len(source)) == [1, 1, 0, 0, 0, 1, 0, 0]
    assert expand(payload["regions"]["b"], len(source)) == [0, 0, 1, 1, 1, 0, 1, 1]


def test_reordered_split_faces():
    # Source 5 splits across triangles 0,1,2 and a later 7; source 2 splits
    # into 3,4. The per-triangle source order is not ascending.
    source = [5, 5, 5, 2, 2, 9, 9, 5]
    payload = pack_regions(source, {"bundle": [5, 2]})
    check_payload(
        payload,
        source,
        {"runs": [[0, 5], [7, 1]], "regions": {"bundle": [[0, 5], [7, 1]]}},
    )
    assert expand(payload["runs"], len(source)) == [1, 1, 1, 1, 1, 0, 0, 1]


def test_generator_input_and_insertion_order():
    source = [7, 7, 4, 4, 9]
    regions = {"first": (x for x in [7]), "second": (x for x in [4, 9])}
    payload = pack_regions(iter(source), regions)
    assert list(payload["regions"]) == ["first", "second"]
    assert payload["regions"]["first"] == [[0, 2]]
    assert payload["regions"]["second"] == [[2, 3]]
    assert payload["runs"] == [[0, 5]]
    assert validate_regions(payload, len(source)) is True


def test_hand_built_valid_payload():
    triangle_count = 6
    payload = {
        "runs": [[0, 2], [3, 2]],
        "regions": {"upper": [[0, 2]], "lower": [[3, 2]]},
    }
    assert validate_regions(payload, triangle_count) is True
    tuple_payload = {
        "runs": ((0, 2), (3, 2)),
        "regions": {"upper": ((0, 2),), "lower": ((3, 2),)},
    }
    assert validate_regions(tuple_payload, triangle_count) is True


def test_pack_regions_errors():
    source = [0, 0, 1, 1, 2, 2]
    cases = [
        ("negative face", source, {"a": [-1]}),
        ("bool face", source, {"a": [True]}),
        ("string faces", source, {"a": "01"}),
        ("missing source", source, {"a": [9]}),
        ("empty region faces", source, {"a": []}),
        ("empty region name", source, {"": [0]}),
        ("whitespace region name", source, {"   ": [0]}),
        ("non-str region name", source, {123: [0]}),
        ("cross-region overlap", source, {"a": [0, 1], "b": [1, 2]}),
        ("self overlap across regions", source, {"a": [0], "b": [0]}),
    ]
    for label, src, regions in cases:
        try:
            pack_regions(src, regions)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError: {label}")
    expect_value_error(pack_regions, source, ["not", "a", "dict"])
    expect_value_error(pack_regions, source, {})


def test_validate_regions_structure_errors():
    count = 5
    good_regions = {"a": [[0, 2]], "b": [[3, 2]]}
    good_union = [[0, 2], [3, 2]]
    cases = [
        ("non-dict payload", ["not", "dict"]),
        ("missing runs", {"regions": good_regions}),
        ("missing regions", {"runs": good_union}),
        ("regions not dict", {"runs": good_union, "regions": [["a", [[0, 2]]]]}),
        ("empty regions", {"runs": [], "regions": {}}),
        ("empty name", {"runs": good_union, "regions": {"": [[0, 2]], "b": [[3, 2]]}}),
        ("non-str name", {"runs": good_union, "regions": {7: [[0, 2]], "b": [[3, 2]]}}),
        ("runs not list", {"runs": "abc", "regions": good_regions}),
        ("region runs not list", {"runs": good_union, "regions": {"a": "x", "b": [[3, 2]]}}),
        ("run not a pair", {"runs": [[0, 1, 2]], "regions": {"a": [[0, 2]]}}),
        ("empty region", {"runs": good_union, "regions": {"a": [], "b": [[3, 2]]}}),
        ("bool run value", {"runs": [[True, 2]], "regions": {"a": [[0, 2]]}}),
        ("non-int run value", {"runs": [["0", 2]], "regions": {"a": [[0, 2]]}}),
        ("negative first", {"runs": [[-1, 2], [3, 2]], "regions": good_regions}),
        ("zero size", {"runs": [[0, 0], [3, 2]], "regions": {"a": [[0, 0]], "b": [[3, 2]]}}),
        ("out of bounds", {"runs": [[0, 10]], "regions": {"a": [[0, 10]]}}),
        ("out of order", {"runs": [[3, 2], [0, 2]], "regions": {"a": [[0, 2]], "b": [[3, 2]]}}),
        ("self-overlap run", {"runs": [[0, 3]], "regions": {"a": [[1, 2]], "b": [[0, 2]]}}),
    ]
    for label, payload in cases:
        try:
            validate_regions(payload, count)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError: {label}")


def test_validate_regions_semantic_errors():
    count = 6
    overlap = {"runs": [[0, 4]], "regions": {"a": [[0, 3]], "b": [[2, 3]]}}
    union_missing = {"runs": [[0, 2]], "regions": {"a": [[0, 2]], "b": [[3, 2]]}}
    union_extra = {
        "runs": [[0, 3], [3, 2]],
        "regions": {"a": [[0, 2]], "b": [[3, 2]]},
    }
    for label, payload in [
        ("cross-region triangle overlap", overlap),
        ("union missing region triangles", union_missing),
        ("union extra uncovered triangle", union_extra),
    ]:
        try:
            validate_regions(payload, count)
        except ValueError:
            continue
        raise AssertionError(f"expected ValueError: {label}")


def test_validate_regions_triangle_count_types():
    payload = {"runs": [[0, 1]], "regions": {"a": [[0, 1]]}}
    expect_value_error(validate_regions, payload, -1)
    expect_value_error(validate_regions, payload, True)
    expect_value_error(validate_regions, payload, 1.5)


def main():
    expect_value_error(pack_regions, [True], {'a': [1]})
    expect_value_error(pack_regions, [0, False], {'a': [0]})
    test_single_region()
    test_multiple_regions_contiguous()
    test_multiple_regions_interleaved()
    test_reordered_split_faces()
    test_generator_input_and_insertion_order()
    test_hand_built_valid_payload()
    test_pack_regions_errors()
    test_validate_regions_structure_errors()
    test_validate_regions_semantic_errors()
    test_validate_regions_triangle_count_types()
    print("SUNGROOM_REGIONS_PASS")


if __name__ == "__main__":
    main()
