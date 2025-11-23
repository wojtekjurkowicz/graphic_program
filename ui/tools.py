"""
Tool implementations for selection and interactive drawing.

Includes:
- SelectTool (handles, body-drag, marquee selection),
- LineTool, RectTool, CircleTool (with dashed preview overlay).
"""

from enum import Enum, auto

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPainter, QPen

from core.primitives import Bezier, Circle, Line, Rect


class ToolKind(Enum):
    """Enumeration of available tools."""

    SELECT = auto()
    LINE = auto()
    RECT = auto()
    CIRCLE = auto()
    BEZIER = auto()


def dashed_pen() -> QPen:
    """Return a dashed black pen used for overlay previews."""
    return QPen(Qt.black, 1, Qt.DashLine)


class BaseTool:
    """Base class for all tools."""

    def __init__(self, canvas):
        self.c = canvas
        self.p0 = None  # Start point
        self.p1 = None  # End point / second reference point

    def on_mouse_press(self, e):
        pass

    def on_mouse_move(self, e):
        pass

    def on_mouse_release(self, e):
        pass

    def draw_overlay(self, qp: QPainter):
        pass


# ======================================================================
# Selection / Editing Tool
# ======================================================================


class SelectTool(BaseTool):
    """
    Selection and editing tool.

    Features:
    - Click near a handle to pick it and drag to move that handle.
    - Click near the shape outline to select the shape (no drag if no handle).
    - Drag the shape by its body (when no handle is picked).
    """

    def __init__(self, canvas):
        super().__init__(canvas)
        self.active_handle = -1
        self.drag_mode = "none"  # "none" | "handle" | "shape" | "marquee"
        self.marquee_p0 = None
        self.marquee_p1 = None

    def on_mouse_press(self, e):
        pt = e.position().toPoint()

        # Try picking an existing shape (handles first, then body)
        picked_shape = None
        picked_handle = -1
        for shape in reversed(self.c.shapes):
            idx = shape.hit_test_handle(pt, tol=6)
            if idx >= 0:
                picked_shape = shape
                picked_handle = idx
                break
            if shape.hit_test_body(pt, tol=4):
                picked_shape = shape
                break

        self.c.set_selected(picked_shape)
        self.active_handle = picked_handle

        # Decide drag mode
        if picked_shape and picked_handle >= 0:
            self.drag_mode = "handle"
        elif picked_shape:
            self.drag_mode = "shape"
        else:
            # Start rectangular selection
            self.drag_mode = "marquee"
            self.marquee_p0 = pt
            self.marquee_p1 = pt

        self.p0 = pt  # remember last mouse position

    def on_mouse_move(self, e):
        pt = e.position().toPoint()

        if self.drag_mode == "handle" and self.c.selected is not None:
            # Move selected handle to cursor position
            self.c.selected.move_handle(self.active_handle, pt)
            self.c.update()

        elif self.drag_mode == "shape" and self.c.selected is not None:
            # Translate whole shape by incremental delta
            dx = pt.x() - self.p0.x()
            dy = pt.y() - self.p0.y()
            if dx or dy:
                self.c.selected.translate(dx, dy)
                self.c.update()

        elif self.drag_mode == "marquee":
            self.marquee_p1 = pt
            self.c.update()

        else:
            hovered_shape = None
            hovered_handle = -1
            for shape in reversed(self.c.shapes):
                hi = shape.hit_test_handle(pt, tol=6)
                if hi >= 0:
                    hovered_shape = shape
                    hovered_handle = hi
                    break
                if shape.hit_test_body(pt, tol=4):
                    hovered_shape = shape
                    break

            self.c.hover_shape = hovered_shape
            self.c.hover_handle = hovered_handle

            if hovered_handle >= 0:
                self.c.setCursor(Qt.CrossCursor)
            elif hovered_shape is not None:
                self.c.setCursor(Qt.SizeAllCursor)
            else:
                self.c.unsetCursor()

            self.c.update()

        self.p0 = pt

    def on_mouse_release(self, e):
        if self.drag_mode == "marquee":
            # finalize marquee selection - pick topmost shape intersecting the rect
            r = self._normalized_rect(self.marquee_p0, self.marquee_p1)
            picked = []

            def _line_rect_intersects(p0: QPoint, p1: QPoint, rect):
                if rect.contains(p0) or rect.contains(p1):
                    return True

                edges = [
                    (rect.topLeft(), rect.topRight()),
                    (rect.topRight(), rect.bottomRight()),
                    (rect.bottomRight(), rect.bottomLeft()),
                    (rect.bottomLeft(), rect.topLeft()),
                ]

                def ccw(a, b, c):
                    return (c.y() - a.y()) * (b.x() - a.x()) > (b.y() - a.y()) * (c.x() - a.x())

                def seg_inter(a, b, c, d):
                    return ccw(a, c, d) != ccw(b, c, d) and ccw(a, b, c) != ccw(a, b, d)

                return any(seg_inter(p0, p1, e0, e1) for e0, e1 in edges)

            for shape in self.c.shapes:
                inside_handle = any(r.contains(h) for h in shape.handles())
                body_hit = shape.hit_test_body(r.center(), tol=6)

                intersects = False
                if isinstance(shape, Line):
                    intersects = _line_rect_intersects(shape.p0, shape.p1, r)

                if inside_handle or body_hit or intersects:
                    picked.append(shape)
            self.c.set_selection(picked)

        self.drag_mode = "none"
        self.active_handle = -1
        self.marquee_p0 = self.marquee_p1 = None
        self.c.update()

    def draw_overlay(self, qp: QPainter):
        # draw marquee if active
        if self.drag_mode == "marquee" and self.marquee_p0 and self.marquee_p1:
            qp.setPen(dashed_pen())
            r = self._normalized_rect(self.marquee_p0, self.marquee_p1)
            qp.drawRect(r)

    # helper
    @staticmethod
    def _normalized_rect(p0, p1):
        from PySide6.QtCore import QRect

        return QRect(p0, p1).normalized()


# ======================================================================
# Drawing Tools
# ======================================================================


class LineTool(BaseTool):
    """Interactive tool for drawing straight lines."""

    def on_mouse_press(self, e):
        self.p0 = self.p1 = e.position().toPoint()

    def on_mouse_move(self, e):
        if self.p0:
            self.p1 = e.position().toPoint()
            self.c.update()

    def on_mouse_release(self, e):
        if self.p0 and self.p1:
            self.c.add_shape(Line(self.p0, self.p1))
        self.p0 = self.p1 = None
        self.c.update()

    def draw_overlay(self, qp: QPainter):
        if self.p0 and self.p1:
            qp.setPen(dashed_pen())
            qp.drawLine(self.p0, self.p1)


class RectTool(BaseTool):
    """Interactive tool for drawing rectangles."""

    def on_mouse_press(self, e):
        self.p0 = self.p1 = e.position().toPoint()

    def on_mouse_move(self, e):
        if self.p0:
            self.p1 = e.position().toPoint()
            self.c.update()

    def on_mouse_release(self, e):
        if self.p0 and self.p1:
            self.c.add_shape(Rect(self.p0, self.p1))
        self.p0 = self.p1 = None
        self.c.update()

    def draw_overlay(self, qp: QPainter):
        if self.p0 and self.p1:
            qp.setPen(dashed_pen())
            r = self.c._rect_from_points(self.p0, self.p1)
            qp.drawRect(r)


class CircleTool(BaseTool):
    """Interactive tool for drawing circles."""

    def on_mouse_press(self, e):
        self.p0 = self.p1 = e.position().toPoint()  # Center

    def on_mouse_move(self, e):
        if self.p0:
            self.p1 = e.position().toPoint()  # Point on circumference
            self.c.update()

    def on_mouse_release(self, e):
        if self.p0 and self.p1:
            self.c.add_shape(Circle(self.p0, self.p1))
        self.p0 = self.p1 = None
        self.c.update()

    def draw_overlay(self, qp: QPainter):
        if self.p0 and self.p1:
            qp.setPen(dashed_pen())
            dx = self.p1.x() - self.p0.x()
            dy = self.p1.y() - self.p0.y()
            r = int((dx * dx + dy * dy) ** 0.5)
            qp.drawEllipse(self.p0, r, r)


class BezierTool(BaseTool):
    def __init__(self, canvas):
        super().__init__(canvas)
        self.degree = 3
        self.collected_points = []

    # Stopień podany przez użytkownika
    def set_degree(self, n: int):
        self.degree = n
        self.collected_points = []

    def on_mouse_press(self, e):
        # Podawanie punktów za pomocą myszy
        pt = e.position().toPoint()
        self.collected_points.append(pt)

        required_points = self.degree + 1

        if len(self.collected_points) == required_points:
            self.c.add_shape(Bezier(self.collected_points))
            self.collected_points = []

        self.c.update()

    def on_mouse_move(self, e):
        self.c.update()

    def on_mouse_release(self, e):
        pass

    def draw_overlay(self, qp: QPainter):
        if not self.collected_points:
            return

        qp.setPen(dashed_pen())

        for pt in self.collected_points:
            qp.drawEllipse(pt, 3, 3)

        if len(self.collected_points) > 1:
            for i in range(len(self.collected_points) - 1):
                qp.drawLine(self.collected_points[i], self.collected_points[i + 1])
