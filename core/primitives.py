"""
Definitions of basic geometric primitives (line, rectangle, circle) with
hit-testing and interactive editing support.

Each shape:
- implements `draw(qp)`,
- returns a list of control points via `handles()`,
- can move a specific control point via `move_handle(idx, to_pt)`,
- can be translated as a whole via `translate(dx, dy)`,
- can test if a point hits the visible outline via `hit_test_body(pt, tol)`.
"""

from __future__ import annotations

import math
from typing import List

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QPainter, QPen


def _plot_line_bresenham(qp: QPainter, p0: QPoint, p1: QPoint):
    """
    Plots a line using Bresenham's integer algorithm (all slopes).
    This version handles all octants and directions without branching.
    """
    x1, y1 = p0.x(), p0.y()
    x2, y2 = p1.x(), p1.y()

    # Calculate deltas and determine step directions
    dx = abs(x2 - x1)
    dy = -abs(y2 - y1)  # Use negative dy for a simplified error check
    sx = 1 if x1 < x2 else -1  # Step direction for x
    sy = 1 if y1 < y2 else -1  # for y

    # err is the decision parameter.
    # It tracks the error from the true line.
    err = dx + dy

    points = []
    while True:
        points.append(QPoint(x1, y1))  # Plot the current point

        # Stop condition: end point
        if x1 == x2 and y1 == y2:
            break

        # e2 is used for integer-only comparisons
        e2 = 2 * err

        # Check if it's time to step in the x-direction
        if e2 >= dy:
            err += dy  # Update error term
            x1 += sx  # Step x

        # Check if it's time to step in the y-direction
        if e2 <= dx:
            err += dx
            y1 += sy

    # Draw all collected points at once for better performance
    qp.drawPoints(points)


def _plot_circle_midpoint(qp: QPainter, center: QPoint, r: int):
    """
    Plots a circle using the Midpoint Circle Algorithm (also known as
    Bresenham's circle algorithm).
    """
    if r <= 0:
        return

    cx, cy = center.x(), center.y()

    # Initial point: starting at (r, 0) on the x-axis
    x = r
    y = 0

    # Decision parameter
    p = 1 - r

    points = []

    def plot_octants(cx, cy, x, y):
        """Helper to plot a point in all 8 octants using symmetry."""
        points.append(QPoint(cx + x, cy + y))  # 1
        points.append(QPoint(cx - x, cy + y))  # 4
        points.append(QPoint(cx + x, cy - y))  # 8
        points.append(QPoint(cx - x, cy - y))  # 5
        # Avoid plotting duplicates if x == y (on the 45-degree line)
        if x != y:
            points.append(QPoint(cx + y, cy + x))  # 2
            points.append(QPoint(cx - y, cy + x))  # 3
            points.append(QPoint(cx + y, cy - x))  # 7
            points.append(QPoint(cx - y, cy - x))  # 6

    # Plot the initial point and its symmetric partners
    plot_octants(cx, cy, x, y)

    # Iterate only through the first octant
    while x > y:
        y += 1
        if p <= 0:
            p = p + 2 * y + 1
        else:
            x -= 1
            p = p + 2 * y - 2 * x + 1

        if x < y:
            break

        # Plot the newly calculated point and its 7 symmetric partners
        plot_octants(cx, cy, x, y)

    qp.drawPoints(points)


class Shape:
    """Abstract base class for drawable and editable shapes."""

    # ---------- Rendering ----------
    def draw(self, qp: QPainter) -> None:
        """Draw the shape using the provided QPainter."""
        raise NotImplementedError

    # ---------- Editing API ----------
    def handles(self) -> List[QPoint]:
        """Return a list of handle positions (control points)."""
        raise NotImplementedError

    def move_handle(self, idx: int, to_pt: QPoint) -> None:
        """Move a given handle to a new position."""
        raise NotImplementedError

    def translate(self, dx: int, dy: int) -> None:
        """Translate the entire shape by (dx, dy)."""
        raise NotImplementedError

    # ---------- Hit-testing ----------
    def hit_test_handle(self, pt: QPoint, tol: int = 6) -> int:
        """
        Return index of the handle hit by `pt` within `tol` pixels,
        or -1 if no handle is hit.
        """
        for i, h in enumerate(self.handles()):
            if abs(h.x() - pt.x()) <= tol and abs(h.y() - pt.y()) <= tol:
                return i
        return -1

    def hit_test_body(self, pt: QPoint, tol: int = 4) -> bool:
        """
        Return True if `pt` hits the visible outline/edge of the shape
        within `tol` pixels. Used for selecting the shape when not
        grabbing a handle.
        """
        raise NotImplementedError


# ======================================================================
# Line
# ======================================================================


class Line(Shape):
    """Line segment defined by two endpoints."""

    def __init__(self, p0: QPoint, p1: QPoint) -> None:
        self.p0 = QPoint(p0)
        self.p1 = QPoint(p1)

    def draw(self, qp: QPainter) -> None:
        """Render the line on the given QPainter."""
        qp.setPen(QPen(Qt.black, 2))
        _plot_line_bresenham(qp, self.p0, self.p1)

    # ----- Editing -----
    def handles(self) -> List[QPoint]:
        return [self.p0, self.p1]

    def move_handle(self, idx: int, to_pt: QPoint) -> None:
        if idx == 0:
            self.p0 = QPoint(to_pt)
        elif idx == 1:
            self.p1 = QPoint(to_pt)

    def translate(self, dx: int, dy: int) -> None:
        self.p0 += QPoint(dx, dy)
        self.p1 += QPoint(dx, dy)

    # ----- Hit-testing -----
    def hit_test_body(self, pt: QPoint, tol: int = 4) -> bool:
        # Distance from point to segment <= tol
        x, y = pt.x(), pt.y()
        x1, y1 = self.p0.x(), self.p0.y()
        x2, y2 = self.p1.x(), self.p1.y()

        # Handle a degenerate case quickly
        if x1 == x2 and y1 == y2:
            return abs(x - x1) <= tol and abs(y - y1) <= tol

        # Project pt onto the segment
        vx, vy = x2 - x1, y2 - y1
        wx, wy = x - x1, y - y1

        seg_len2 = vx * vx + vy * vy
        if seg_len2 == 0:
            return abs(x - x1) <= tol and abs(y - y1) <= tol

        t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len2))
        px, py = x1 + t * vx, y1 + t * vy
        dist = math.hypot(px - x, py - y)
        return dist <= tol


# ======================================================================
# Rectangle
# ======================================================================


class Rect(Shape):
    """Axis-aligned rectangle defined by two corners p0 (x0,y0) and p1 (x1,y1)."""

    def __init__(self, p0: QPoint, p1: QPoint) -> None:
        self.p0 = QPoint(p0)
        self.p1 = QPoint(p1)

    def _rect_norm(self) -> QRect:
        return QRect(self.p0, self.p1).normalized()

    def draw(self, qp: QPainter) -> None:
        """Render the rectangle on the given QPainter."""
        qp.setPen(QPen(Qt.black, 2))
        r = self._rect_norm()
        p0 = r.topLeft()
        p1 = r.topRight()
        p2 = r.bottomRight()
        p3 = r.bottomLeft()

        _plot_line_bresenham(qp, p0, p1)
        _plot_line_bresenham(qp, p1, p2)
        _plot_line_bresenham(qp, p2, p3)
        _plot_line_bresenham(qp, p3, p0)

    # ----- Editing -----
    def handles(self) -> List[QPoint]:
        x0, y0 = self.p0.x(), self.p0.y()
        x1, y1 = self.p1.x(), self.p1.y()
        return [QPoint(x0, y0), QPoint(x1, y0), QPoint(x1, y1), QPoint(x0, y1)]

    def move_handle(self, idx: int, to_pt: QPoint) -> None:
        x0, y0 = self.p0.x(), self.p0.y()
        x1, y1 = self.p1.x(), self.p1.y()
        if idx == 0:  # move (x0, y0)
            x0, y0 = to_pt.x(), to_pt.y()
        elif idx == 1:  # move (x1, y0)
            x1, y0 = to_pt.x(), to_pt.y()
        elif idx == 2:  # move (x1, y1)
            x1, y1 = to_pt.x(), to_pt.y()
        elif idx == 3:  # move (x0, y1)
            x0, y1 = to_pt.x(), to_pt.y()
        self.p0 = QPoint(x0, y0)
        self.p1 = QPoint(x1, y1)

    def translate(self, dx: int, dy: int) -> None:
        self.p0 += QPoint(dx, dy)
        self.p1 += QPoint(dx, dy)

    # ----- Hit-testing -----
    def hit_test_body(self, pt: QPoint, tol: int = 4) -> bool:
        r = self._rect_norm().adjusted(-tol, -tol, tol, tol)  # expand for tolerance
        if not r.contains(pt):
            return False
        # Close to any edge counts as a hit
        r_in = self._rect_norm().adjusted(tol, tol, -tol, -tol)
        return not r_in.contains(pt)


# ======================================================================
# Circle
# ======================================================================


class Circle(Shape):
    """Circle defined by its center and a point on its perimeter."""

    def __init__(self, center: QPoint, edge: QPoint) -> None:
        self.center = QPoint(center)
        self.edge = QPoint(edge)

    def _radius(self) -> int:
        dx = self.edge.x() - self.center.x()
        dy = self.edge.y() - self.center.y()
        return int(round(math.hypot(dx, dy)))

    def draw(self, qp: QPainter) -> None:
        """Render the circle on the given QPainter."""
        qp.setPen(QPen(Qt.black, 2))
        r = self._radius()
        _plot_circle_midpoint(qp, self.center, r)

    # ----- Editing -----
    def handles(self) -> List[QPoint]:
        # Two handles: 0=center, 1=point on circumference
        return [self.center, self.edge]

    def move_handle(self, idx: int, to_pt: QPoint) -> None:
        if idx == 0:
            # Moving the center keeps radius: shift both points by delta
            delta = to_pt - self.center
            self.center = QPoint(to_pt)
            self.edge += delta
        elif idx == 1:
            # Moving the edge changes radius
            self.edge = QPoint(to_pt)

    def translate(self, dx: int, dy: int) -> None:
        delta = QPoint(dx, dy)
        self.center += delta
        self.edge += delta

    # ----- Hit-testing -----
    def hit_test_body(self, pt: QPoint, tol: int = 4) -> bool:
        r = self._radius()
        d = math.hypot(pt.x() - self.center.x(), pt.y() - self.center.y())
        return abs(d - r) <= tol


class Bezier(Shape):
    def __init__(self, points: List[QPoint]) -> None:
        self.points = [QPoint(p) for p in points]

    # Rysowanie krzywej Beziera o dowolnym stopniu
    def draw(self, qp: QPainter) -> None:
        if not self.points:
            return

        qp.setPen(QPen(Qt.gray, 1, Qt.DashLine))
        for i in range(len(self.points) - 1):
            _plot_line_bresenham(qp, self.points[i], self.points[i + 1])

        qp.setPen(QPen(Qt.black, 2))

        n = len(self.points) - 1
        if n < 1:
            if len(self.points) == 1:
                qp.drawPoint(self.points[0])
            return

        steps = 100

        def bernstein(i, n, t):
            binom = math.factorial(n) // (math.factorial(i) * math.factorial(n - i))
            return binom * (t**i) * ((1 - t) ** (n - i))

        prev_p = self.points[0]

        # Przy modyfikacji zmiany są na bieżąco rysowane
        for s in range(1, steps + 1):
            t = s / steps
            x, y = 0.0, 0.0

            for i, p in enumerate(self.points):
                b = bernstein(i, n, t)
                x += p.x() * b
                y += p.y() * b

            curr_p = QPoint(int(x), int(y))

            _plot_line_bresenham(qp, prev_p, curr_p)

            prev_p = curr_p

    # Modyfikacja punktów charakterystycznych za pomocą myszy
    def handles(self) -> List[QPoint]:
        return self.points

    def move_handle(self, idx: int, to_pt: QPoint) -> None:
        if 0 <= idx < len(self.points):
            self.points[idx] = QPoint(to_pt)

    def translate(self, dx: int, dy: int) -> None:
        delta = QPoint(dx, dy)
        for i in range(len(self.points)):
            self.points[i] += delta

    def hit_test_body(self, pt: QPoint, tol: int = 4) -> bool:
        for i in range(len(self.points) - 1):
            p1 = self.points[i]
            p2 = self.points[i + 1]

            x, y = pt.x(), pt.y()
            x1, y1 = p1.x(), p1.y()
            x2, y2 = p2.x(), p2.y()

            vx, vy = x2 - x1, y2 - y1
            wx, wy = x - x1, y - y1
            seg_len2 = vx * vx + vy * vy

            if seg_len2 == 0:
                dist = math.hypot(x - x1, y - y1)
            else:
                t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len2))
                px, py = x1 + t * vx, y1 + t * vy
                dist = math.hypot(px - x, py - y)

            if dist <= tol:
                return True
        return False
