"""
Canvas widget responsible for drawing and user interaction.

It manages:
- A list of drawn shapes.
- The currently active drawing tool.
- Selection and handle rendering for interactive editing.
"""

from __future__ import annotations

import json
from enum import Enum, auto
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .panels.common_3d import Base3DRenderer
from .tools import BezierTool, CircleTool, LineTool, RectTool, SelectTool, ToolKind

HANDLE_SIZE = 6  # Square handle side length (in pixels)


class CanvasMode(Enum):
    SELECTION = auto()
    LINE_DRAWING = auto()
    RECTANGLE_DRAWING = auto()
    CIRCLE_DRAWING = auto()
    RASTER_DRAWING = auto()
    CUBE_DRAWING = auto()
    CONE_DRAWING = auto()
    BEZIER_DRAWING = auto()


class Canvas(QWidget):
    """Interactive drawing surface that supports basic geometric primitives."""

    selection_changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)

        self.setMinimumSize(800, 600)
        self.background_color = QColor("white")

        # --- Vector State ---
        self.shapes = []
        self.selected = None  # currently selected shape or None
        self.hover_shape = None
        self.hover_handle = -1
        self.selected_items: list = []

        # --- Raster state ---
        self.image: QImage | None = None
        self.is_raster_mode: bool = False
        self.zoom: float = 1.0
        self.pan_offset: QPointF = QPointF(0, 0)
        self._last_pan_pos: QPoint | None = None

        self.active_3d_renderer: Base3DRenderer | None = None
        self.last_3d_mouse_pos: QPoint | None = None

        # History stacks
        self._undo: List[Dict[str, Any]] = []
        self._redo: List[Dict[str, Any]] = []
        self._pending_before: Optional[Dict[str, Any]] = None  # snapshot taken at mouse press

        # Default tool is line
        self.tool_kind = ToolKind.LINE
        self.tool = LineTool(self)
        self.mode = CanvasMode.SELECTION

        # Enable mouse move events without pressing any buttons
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)  # so Delete / Ctrl+Z / Ctrl+Y work

    # --------------------------------------------------------------------------
    # Toolbar interaction
    # --------------------------------------------------------------------------
    def set_mode(self, mode: CanvasMode, renderer: Base3DRenderer | None = None) -> None:
        self.mode = mode
        if mode in (CanvasMode.CUBE_DRAWING, CanvasMode.CONE_DRAWING):
            self.active_3d_renderer = renderer
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.active_3d_renderer = None
            self.set_tool(ToolKind.SELECT)

        self.update()

    def set_tool(self, kind: ToolKind, **kwargs) -> None:
        """Switch to the selected drawing tool."""
        if self.is_raster_mode and kind != ToolKind.SELECT:
            kind = ToolKind.SELECT

        self.mode = CanvasMode.SELECTION

        self.tool_kind = kind
        if kind == ToolKind.SELECT:
            self.tool = SelectTool(self)
        elif kind == ToolKind.LINE:
            self.tool = LineTool(self)
        elif kind == ToolKind.RECT:
            self.tool = RectTool(self)
        elif kind == ToolKind.CIRCLE:
            self.tool = CircleTool(self)
        elif kind == ToolKind.BEZIER:
            self.tool = BezierTool(self)
            if "degree" in kwargs:
                self.tool.set_degree(kwargs["degree"])

        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def set_image(self, image: QImage | None):
        self.history_begin()
        self.image = image
        self.shapes.clear()
        self.set_selected(None)
        self.zoom = 1.0
        self.pan_offset = QPointF(0, 0)
        self.history_end_if_changed("Load Image")
        self.update()

    def has_image(self) -> bool:
        return self.image is not None

    def clear(self) -> None:
        """Remove all shapes AND the image from the canvas."""
        self.history_begin()
        self.shapes.clear()
        self.selected = None
        self.image = None  # Też czyść obraz
        self.zoom = 1.0
        self.pan_offset = QPointF(0, 0)
        self.history_end_if_changed("Clear")
        self.update()

    # --------------------------------------------------------------------------
    # Mouse / keyboard events
    # --------------------------------------------------------------------------
    def mousePressEvent(self, e):
        self.setFocus(Qt.MouseFocusReason)

        if self.is_raster_mode:
            if e.button() == Qt.RightButton or e.button() == Qt.MiddleButton:
                self._last_pan_pos = e.position().toPoint()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if self.active_3d_renderer and e.button() == Qt.LeftButton:
            self.last_3d_mouse_pos = e.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            return

        self.history_begin()
        self.tool.on_mouse_press(e)

    def mouseMoveEvent(self, e):
        if self.is_raster_mode:
            if e.buttons() & (Qt.RightButton | Qt.MiddleButton) and self._last_pan_pos:
                delta = e.position().toPoint() - self._last_pan_pos
                self.pan_offset += delta
                self._last_pan_pos = e.position().toPoint()
                self.update()
            return

        # (b, c) Użytkownik powinien mieć możliwość obracania (kostką / stożkiem)
        # Ten kod obsługuje obracanie dla aktywnego modelu 3D
        if self.active_3d_renderer and (e.buttons() & Qt.LeftButton) and self.last_3d_mouse_pos:
            current_pos = e.position().toPoint()
            delta_x = current_pos.x() - self.last_3d_mouse_pos.x()
            delta_y = current_pos.y() - self.last_3d_mouse_pos.y()

            if self.active_3d_renderer:
                self.active_3d_renderer.rotate(delta_x, delta_y)

            self.last_3d_mouse_pos = current_pos
            self.update()
            return

        self.tool.on_mouse_move(e)

    def mouseReleaseEvent(self, e):
        if self.is_raster_mode:
            if e.button() == Qt.RightButton or e.button() == Qt.MiddleButton:
                self._last_pan_pos = None
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return

        if self.active_3d_renderer and e.button() == Qt.LeftButton:
            self.last_3d_mouse_pos = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.update()
            return

        self.tool.on_mouse_release(e)
        self.history_end_if_changed("Edit/Draw")

    def wheelEvent(self, e):
        if not self.is_raster_mode:
            super().wheelEvent(e)
            return

        anchor_pos = e.position()
        anchor_world_before = (anchor_pos - self.pan_offset) / self.zoom

        delta = e.angleDelta().y()
        if delta > 0:
            self.zoom *= 1.25
        elif delta < 0:
            self.zoom *= 0.8

        self.zoom = max(0.1, min(self.zoom, 100.0))

        anchor_world_after = (anchor_pos - self.pan_offset) / self.zoom
        self.pan_offset += (anchor_world_after - anchor_world_before) * self.zoom

        self.update()

    def keyPressEvent(self, e) -> None:
        """Handle Delete (remove) and Ctrl+Z / Ctrl+Y."""
        if self.active_3d_renderer:
            super().keyPressEvent(e)
            return

        if self.is_raster_mode and e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            return

        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            to_delete = (
                self.selected_items
                if self.selected_items
                else ([self.selected] if self.selected else [])
            )
            if to_delete:
                self.history_begin()
                self.shapes = [s for s in self.shapes if s not in to_delete]
                self.set_selection([])
                self.history_end_if_changed("Delete")
                self.update()
            return

        if e.key() == Qt.Key_Z and (e.modifiers() & Qt.ControlModifier):
            self.undo()
            return
        if e.key() == Qt.Key_Y and (e.modifiers() & Qt.ControlModifier):
            self.redo()
            return

        super().keyPressEvent(e)

    # --------------------------------------------------------------------------
    # Painting routine
    # --------------------------------------------------------------------------
    def paintEvent(self, event) -> None:
        """Render the background, all shapes, overlay, and selection handles."""
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing, True)
        qp.fillRect(self.rect(), self.background_color)

        if self.is_raster_mode and self.image:
            self._draw_raster_view(qp)
        else:
            for s in self.shapes:
                s.draw(qp)
            self.tool.draw_overlay(qp)
            for s in self.selected_items:
                hover_for_s = self.hover_handle if self.hover_shape is s else -1
                Canvas._draw_handles(qp, s, hover_for_s)

        # (b, c) Rysowanie aktywnego modelu 3D (kostki lub stożka) na canvasie
        if self.active_3d_renderer:
            qp.fillRect(self.rect(), QColor(255, 255, 255, 200))
            self.active_3d_renderer.render(qp, self.width(), self.height())

    def _draw_raster_view(self, qp: QPainter):
        if not self.image:
            return

        qp.save()
        qp.translate(self.pan_offset)
        qp.scale(self.zoom, self.zoom)

        if self.zoom < 1.0:
            qp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        qp.drawImage(0, 0, self.image)

        qp.restore()

        if self.zoom < 10:
            return

        img_rect = self.image.rect()

        top_left_img_f = (QPointF(self.rect().topLeft()) - self.pan_offset) / self.zoom
        bot_right_img_f = (QPointF(self.rect().bottomRight()) - self.pan_offset) / self.zoom
        visible_img_rect = QRectF(top_left_img_f, bot_right_img_f).toRect()

        draw_rect_img = visible_img_rect.intersected(img_rect)

        grid_pen = QPen(QColor(100, 100, 100, 100), 0)
        text_pen = QPen(QColor(0, 0, 0))
        font = qp.font()
        font.setPointSizeF(8)
        qp.setFont(font)

        for y in range(draw_rect_img.top(), draw_rect_img.bottom() + 1):
            for x in range(draw_rect_img.left(), draw_rect_img.right() + 1):
                px_top_left_screen = (QPointF(x, y) * self.zoom) + self.pan_offset
                px_screen_rect = QRectF(px_top_left_screen, QSizeF(self.zoom, self.zoom))

                qp.setPen(grid_pen)
                qp.drawRect(px_screen_rect)

                color = self.image.pixelColor(x, y)
                text = f"R:{color.red()}\nG:{color.green()}\nB:{color.blue()}"
                qp.setPen(text_pen)

                text_rect = px_screen_rect.adjusted(2, 2, -2, -2)
                if text_rect.width() > 10:
                    qp.drawText(
                        text_rect, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, text
                    )

    # --------------------------------------------------------------------------
    # Helpers (static)
    # --------------------------------------------------------------------------
    @staticmethod
    def _rect_from_points(p0, p1) -> QRect:
        """Return a normalized QRect constructed from two points."""
        r = QRect(p0, p1)
        return r.normalized()

    @staticmethod
    def _draw_handles(qp: QPainter, shape, hover_idx: int = -1) -> None:
        """Draw square handles for the given shape."""
        qp.setPen(QPen(Qt.black))
        for i, h in enumerate(shape.handles()):
            x = h.x() - HANDLE_SIZE // 2
            y = h.y() - HANDLE_SIZE // 2
            fill = QColor("yellow") if i == hover_idx else QColor("white")
            qp.fillRect(QRect(x, y, HANDLE_SIZE, HANDLE_SIZE), fill)
            qp.drawRect(QRect(x, y, HANDLE_SIZE, HANDLE_SIZE))

    # ------------------------------------------------------------------
    # History API
    # ------------------------------------------------------------------
    def history_begin(self) -> None:
        """Capture a 'before' snapshot at the start of an interaction."""
        self._pending_before = self._serialize_state()

    def history_end_if_changed(self, _label: str = "") -> None:
        """
        If state changed since `history_begin`, push the 'before' snapshot
        onto the undo stack and clear redo.
        """
        if self._pending_before is None:
            return
        after = self._serialize_state()

        state_changed = (
            after["shapes"] != self._pending_before["shapes"]
            or after["image_id"] != self._pending_before["image_id"]
        )

        if state_changed:
            self._undo.append(self._pending_before)
            self._redo.clear()
        self._pending_before = None

    def undo(self) -> None:
        """Revert to the previous state (if any), pushing current to redo."""
        if not self._undo:
            return
        current = self._serialize_state()
        prev = self._undo.pop()
        self._redo.append(current)
        self._restore_state(prev)
        self.update()

    def redo(self) -> None:
        """Re-apply a state from the redo stack (if any), pushing current to undo"""
        if not self._redo:
            return
        current = self._serialize_state()
        nxt = self._redo.pop()
        self._undo.append(current)
        self._restore_state(nxt)
        self.update()

    # ------------------------------------------------------------------
    # Serialization of shapes + selection (internal)
    # ------------------------------------------------------------------
    def _serialize_state(self) -> Dict[str, Any]:
        """Serialize shapes and selection to a plain-Python structure."""

        def pt(t: QPoint):
            return int(t.x()), int(t.y())

        data: List[Dict[str, Any]] = []
        for s in self.shapes:
            cls = s.__class__.__name__
            if cls == "Line":
                data.append({"type": "Line", "p0": pt(s.p0), "p1": pt(s.p1)})
            elif cls == "Rect":
                data.append({"type": "Rect", "p0": pt(s.p0), "p1": pt(s.p1)})
            elif cls == "Circle":
                data.append({"type": "Circle", "center": pt(s.center), "edge": pt(s.edge)})

        sel_idx = self.shapes.index(self.selected) if self.selected in self.shapes else -1
        image_id = id(self.image) if self.image else None

        return {"shapes": data, "selected": sel_idx, "image_id": image_id}

    def _restore_state(self, snapshot: Dict[str, Any]) -> None:
        """Restore shapes and selection from a snapshot."""
        from core.primitives import Circle, Line, Rect  # local import to avoid cycles

        def qpt(t):
            return QPoint(int(t[0]), int(t[1]))

        restored = []
        for item in snapshot.get("shapes", []):
            t = item["type"]
            if t == "Line":
                restored.append(Line(qpt(item["p0"]), qpt(item["p1"])))
            elif t == "Rect":
                restored.append(Rect(qpt(item["p0"]), qpt(item["p1"])))
            elif t == "Circle":
                restored.append(Circle(qpt(item["center"]), qpt(item["edge"])))
        self.shapes = restored

        sel_idx = snapshot.get("selected", -1)
        self.selected = self.shapes[sel_idx] if 0 <= sel_idx < len(self.shapes) else None

        if snapshot.get("image_id") is None and self.image is not None:
            self.set_image(None)
            self.is_raster_mode = False
        elif snapshot.get("image_id") is not None and self.image is None:
            pass

    def set_selected(self, shape) -> None:
        self.selected = shape
        self.selected_items = [shape] if shape else []
        self.update()
        self.selection_changed.emit()

    def set_selection(self, shapes: list) -> None:
        self.selected_items = [s for s in shapes if s in self.shapes]
        self.selected = self.selected_items[0] if self.selected_items else None
        self.update()
        self.selection_changed.emit()

    def add_shape(self, shape) -> None:
        """Append shape with history + auto-select."""
        self.history_begin()
        self.shapes.append(shape)
        self.set_selected(shape)
        self.history_end_if_changed("Add shape")
        self.update()

    # ----- JSON file -----
    def save_to_file(self, path: str) -> None:
        """Save current scene (shapes + selection) to a JSON file."""
        if self.is_raster_mode:
            raise Exception("Cannot save raster image as vector scene (.json).")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._serialize_state(), f, ensure_ascii=False, indent=2)

    def load_from_file(self, path: str) -> None:
        """Load scene from a JSON file (replaces current shapes)."""
        with open(path, "r", encoding="utf-8") as f:
            snapshot = json.load(f)
        self._restore_state(snapshot)
        self.set_image(None)
        self.update()
