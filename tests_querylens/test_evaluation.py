"""Direct tests for the semantic regression result comparison."""

from querylens.evaluation import equivalent


def test_equivalent_accepts_identical_rows():
    rows = [["2025-01-01T00:00:00", 1234.56], ["2025-02-01T00:00:00", 0.0]]
    assert equivalent(rows, [list(row) for row in rows])
    assert equivalent([], [])


def test_equivalent_tolerates_cent_level_rounding_only():
    assert equivalent([[100.01]], [[100.0]])
    assert equivalent([[99.99]], [[100.0]])
    assert not equivalent([[100.02]], [[100.0]])
    assert not equivalent([[99.98]], [[100.0]])


def test_equivalent_rejects_shape_mismatches():
    assert not equivalent([[1.0]], [[1.0], [2.0]])
    assert not equivalent([[1.0], [2.0]], [[1.0]])
    assert not equivalent([["Web", 1.0]], [["Web"]])
    assert not equivalent([["Web"]], [["Web", 1.0]])


def test_equivalent_requires_exact_non_numeric_values():
    assert equivalent([["Web", 10]], [["Web", 10.0]])
    assert not equivalent([["web", 10.0]], [["Web", 10.0]])
    assert not equivalent([[None]], [[0.0]])
    assert not equivalent([["100.00"]], [[100.0]])


def test_equivalent_compares_every_row_not_just_the_first():
    actual = [["East", 10.0], ["West", 20.0]]
    assert equivalent(actual, [["East", 10.0], ["West", 20.01]])
    assert not equivalent(actual, [["East", 10.0], ["West", 21.0]])
    assert not equivalent(actual, [["West", 20.0], ["East", 10.0]])
