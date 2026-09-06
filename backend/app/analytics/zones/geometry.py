"""Geometric algorithms for Point-in-Polygon and Line-Crossing spatial evaluation.

Operates purely on 2D image pixel coordinates (x, y).
"""

from typing import List, Tuple, Optional


def is_point_in_polygon(point: Tuple[int, int], polygon: List[Tuple[int, int]]) -> bool:
    """Determine if a 2D point (x, y) lies inside a polygon using Ray Casting algorithm.

    Args:
        point: (x, y) tuple representing test point coordinates.
        polygon: List of (x, y) vertices defining the closed polygon perimeter.

    Returns:
        True if the point is strictly inside or on the boundary of the polygon, False otherwise.
    """
    if len(polygon) < 3:
        return False

    px, py = float(point[0]), float(point[1])
    n = len(polygon)
    inside = False

    p1x, p1y = float(polygon[0][0]), float(polygon[0][1])

    for i in range(1, n + 1):
        p2x, p2y = float(polygon[i % n][0]), float(polygon[i % n][1])

        # Check point on vertex
        if (px == p1x and py == p1y) or (px == p2x and py == p2y):
            return True

        # Check edge intersection with horizontal ray extending to the right
        if min(p1y, p2y) < py <= max(p1y, p2y):
            # Compute x-coordinate of intersection of edge with line y = py
            if p1y != p2y:
                x_inters = (py - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                if px == x_inters:
                    return True  # Point is exactly on the boundary edge
                if px < x_inters:
                    inside = not inside

        # Check point on horizontal edge
        if p1y == p2y == py and min(p1x, p2x) <= px <= max(p1x, p2x):
            return True

        p1x, p1y = p2x, p2y

    return inside


def point_side_of_line(
    point: Tuple[int, int],
    line_start: Tuple[int, int],
    line_end: Tuple[int, int],
) -> float:
    """Determine which side of a directed line segment A -> B a point P lies on.

    Returns signed value:
        > 0 : Point is on Side A (Left of directed vector A -> B)
        < 0 : Point is on Side B (Right of directed vector A -> B)
        = 0 : Point is collinear with A -> B
    """
    x1, y1 = float(line_start[0]), float(line_start[1])
    x2, y2 = float(line_end[0]), float(line_end[1])
    px, py = float(point[0]), float(point[1])

    # 2D cross product of (B - A) x (P - A)
    return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)


def _ccw(A: Tuple[float, float], B: Tuple[float, float], C: Tuple[float, float]) -> bool:
    """Return True if points A, B, C are in counter-clockwise order."""
    return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])


def line_segments_intersect(
    p1: Tuple[int, int],
    p2: Tuple[int, int],
    q1: Tuple[int, int],
    q2: Tuple[int, int],
) -> bool:
    """Check whether line segment P1-P2 intersects line segment Q1-Q2."""
    A = (float(p1[0]), float(p1[1]))
    B = (float(p2[0]), float(p2[1]))
    C = (float(q1[0]), float(q1[1]))
    D = (float(q2[0]), float(q2[1]))

    return _ccw(A, C, D) != _ccw(B, C, D) and _ccw(A, B, C) != _ccw(A, B, D)


def check_line_crossing(
    prev_point: Tuple[int, int],
    curr_point: Tuple[int, int],
    line_start: Tuple[int, int],
    line_end: Tuple[int, int],
    direction_rule: str = "ANY",
) -> Tuple[bool, Optional[str]]:
    """Evaluate whether moving from prev_point to curr_point crossed line_start -> line_end.

    Args:
        prev_point: Previous frame center point (x, y).
        curr_point: Current frame center point (x, y).
        line_start: Line zone point A (x, y).
        line_end: Line zone point B (x, y).
        direction_rule: "ANY", "A_TO_B", or "B_TO_A".

    Returns:
        (crossed: bool, direction: "A_TO_B" | "B_TO_A" | None)
    """
    if prev_point == curr_point:
        return False, None

    # 1. Geometric intersection test
    if not line_segments_intersect(prev_point, curr_point, line_start, line_end):
        return False, None

    # 2. Direction orientation test
    side_prev = point_side_of_line(prev_point, line_start, line_end)
    side_curr = point_side_of_line(curr_point, line_start, line_end)

    # If neither point is strictly on one side, or both on same side, no valid crossing
    if side_prev == 0 and side_curr == 0:
        return False, None

    # Determine crossing direction
    if side_prev > 0 and side_curr <= 0:
        detected_dir = "A_TO_B"
    elif side_prev < 0 and side_curr >= 0:
        detected_dir = "B_TO_A"
    else:
        return False, None

    # 3. Match against configured direction rule
    rule = direction_rule.upper().strip()
    if rule == "ANY" or rule == detected_dir:
        return True, detected_dir

    return False, None
