"""Unit tests for spatial geometry functions in IBVAP Virtual Fence system."""

import pytest
from app.analytics.zones.geometry import (
    is_point_in_polygon,
    point_side_of_line,
    line_segments_intersect,
    check_line_crossing,
)


def test_point_in_polygon_square():
    """Verify point in polygon for simple axis-aligned square."""
    square = [(100, 100), (300, 100), (300, 300), (100, 300)]

    # Strictly inside
    assert is_point_in_polygon((200, 200), square) is True
    assert is_point_in_polygon((150, 150), square) is True

    # Strictly outside
    assert is_point_in_polygon((50, 50), square) is False
    assert is_point_in_polygon((400, 200), square) is False
    assert is_point_in_polygon((200, 400), square) is False
    assert is_point_in_polygon((0, 200), square) is False

    # Boundary cases
    assert is_point_in_polygon((100, 100), square) is True  # Vertex
    assert is_point_in_polygon((200, 100), square) is True  # Top edge
    assert is_point_in_polygon((300, 200), square) is True  # Right edge


def test_point_in_polygon_complex_concave():
    """Verify point in polygon for non-convex / L-shaped polygon."""
    # L-shaped polygon
    l_shape = [
        (100, 100),
        (300, 100),
        (300, 200),
        (200, 200),
        (200, 300),
        (100, 300),
    ]

    # Inside main horizontal arm
    assert is_point_in_polygon((150, 150), l_shape) is True
    # Inside main vertical leg
    assert is_point_in_polygon((150, 250), l_shape) is True
    # In the cut-out corner (outside)
    assert is_point_in_polygon((250, 250), l_shape) is False


def test_point_side_of_line():
    """Verify signed side determination relative to directed line segment A -> B."""
    line_start = (100, 200)
    line_end = (500, 200)

    # For horizontal line going right:
    # Points with y > 200 are on the left (Side A, cross product > 0)
    # Points with y < 200 are on the right (Side B, cross product < 0)
    # (Using screen coordinates where y increases downwards)
    side_a_pt = (300, 250)
    side_b_pt = (300, 150)
    on_line_pt = (300, 200)

    assert point_side_of_line(side_a_pt, line_start, line_end) > 0
    assert point_side_of_line(side_b_pt, line_start, line_end) < 0
    assert point_side_of_line(on_line_pt, line_start, line_end) == 0


def test_line_segments_intersect():
    """Verify 2D line segment intersection test."""
    p1 = (100, 100)
    p2 = (100, 300)

    q1 = (50, 200)
    q2 = (250, 200)

    # Crossing perpendicular segments
    assert line_segments_intersect(p1, p2, q1, q2) is True

    # Non-intersecting parallel segments
    assert line_segments_intersect((50, 50), (50, 200), (100, 50), (100, 200)) is False

    # Disjoint segments
    assert line_segments_intersect((0, 0), (10, 10), (100, 100), (200, 200)) is False


def test_check_line_crossing_directional():
    """Verify directional line crossing evaluation rules."""
    line_start = (100, 200)
    line_end = (500, 200)

    # Transition from Side A (y=250) to Side B (y=150) -> Crossing A_TO_B
    prev_a = (300, 250)
    curr_b = (300, 150)

    crossed, direction = check_line_crossing(prev_a, curr_b, line_start, line_end, direction_rule="ANY")
    assert crossed is True
    assert direction == "A_TO_B"

    crossed, direction = check_line_crossing(prev_a, curr_b, line_start, line_end, direction_rule="A_TO_B")
    assert crossed is True
    assert direction == "A_TO_B"

    crossed, direction = check_line_crossing(prev_a, curr_b, line_start, line_end, direction_rule="B_TO_A")
    assert crossed is False
    assert direction is None

    # Transition from Side B (y=150) to Side A (y=250) -> Crossing B_TO_A
    prev_b = (300, 150)
    curr_a = (300, 250)

    crossed, direction = check_line_crossing(prev_b, curr_a, line_start, line_end, direction_rule="B_TO_A")
    assert crossed is True
    assert direction == "B_TO_A"

    crossed, direction = check_line_crossing(prev_b, curr_a, line_start, line_end, direction_rule="A_TO_B")
    assert crossed is False
    assert direction is None


def test_check_line_crossing_no_movement():
    """Verify that stationary points or parallel movements do not trigger line crossing."""
    line_start = (100, 200)
    line_end = (500, 200)

    # Stationary point
    assert check_line_crossing((300, 250), (300, 250), line_start, line_end)[0] is False

    # Movement on same side without crossing
    assert check_line_crossing((200, 250), (400, 250), line_start, line_end)[0] is False
