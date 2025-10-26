"""
Canvas widget responsible for drawing and user interaction.

It manages:
- A list of drawn shapes.
- The currently active drawing tool.
- Selection and handle rendering for interactive editing.
"""

from __future__ import annotations

import json
from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor, QPen
from PySide6.QtCore import Qt, QRect, QPoint, Signal

from .tools import ToolKind, LineTool, RectTool, CircleTool, SelectTool

HANDLE_SIZE = 6  # Square handle side length (in pixels)


class Canvas(QWidget):
    """Interactive drawing surface that supports basic geometric primitives."""
    selection_changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(800, 600)
        self.background_color = QColor("white")

        # List of shapes currently drawn on the canvas
        self.shapes = []

        # Selection state (managed by SelectTool, drawn here)
        self.selected = None  # currently selected shape or None

        # History stacks
        self._undo: List[Dict[str, Any]] = []
        self._redo: List[Dict[str, Any]] = []
        self._pending_before: Optional[Dict[str, Any]] = None  # snapshot taken at mouse press

        # Default tool is line
        self.tool_kind = ToolKind.LINE
        self.tool = LineTool(self)

        # Enable mouse move events without pressing any buttons
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)  # so Delete / Ctrl+Z / Ctrl+Y work

        self.hover_shape = None
        self.hover_handle = -1

        self.selected_items: list = []

    # --------------------------------------------------------------------------
    # Toolbar interaction
    # --------------------------------------------------------------------------
    def set_tool(self, kind: ToolKind) -> None:
        """Switch to the selected drawing tool."""
        self.tool_kind = kind
        self.tool = {
            ToolKind.SELECT:    SelectTool(self),
            ToolKind.LINE:      LineTool(self),
            ToolKind.RECT:      RectTool(self),
            ToolKind.CIRCLE:    CircleTool(self),
        }[kind]
        self.update()

    def clear(self) -> None:
        """Remove all shapes from the canvas."""
        self.history_begin()
        self.shapes.clear()
        self.selected = None
        self.history_end_if_changed("Clear")
        self.update()

    # --------------------------------------------------------------------------
    # Mouse / keyboard events
    # --------------------------------------------------------------------------
    def mousePressEvent(self, e):
        # Grab focus so keyboard shortcuts work immediately after clicking
        self.setFocus(Qt.MouseFocusReason)
        # Take "before" snapshot for potential history entry
        self.history_begin()
        self.tool.on_mouse_press(e)

    def mouseMoveEvent(self, e):    self.tool.on_mouse_move(e)

    def mouseReleaseEvent(self, e):
        self.tool.on_mouse_release(e)
        # If something changed during the interaction, commit one history step
        self.history_end_if_changed("Edit/Draw")

    def keyPressEvent(self, e) -> None:
        """Handle Delete (remove) and Ctrl+Z / Ctrl+Y."""
        # Delete current selection
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            to_delete = self.selected_items if self.selected_items else ([self.selected] if self.selected else [])
            if to_delete:
                self.history_begin()
                self.shapes = [s for s in self.shapes if s not in to_delete]
                self.set_selection([])
                self.history_end_if_changed("Delete")
                self.update()
            return

        # Undo (Ctrl+Z)
        if e.key() == Qt.Key_Z and (e.modifiers() & Qt.ControlModifier):
            self.undo()
            return

        # Redo (Ctrl+Y)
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

        # Draw all existing shapes
        for s in self.shapes:
            s.draw(qp)

        # Draw current in-progress overlay (dashed preview)
        self.tool.draw_overlay(qp)

        # Draw selection handles on top
        for s in self.selected_items:
            hover_for_s = self.hover_handle if self.hover_shape is s else -1
            Canvas._draw_handles(qp, s, hover_for_s)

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
        # Compare ONLY shapes to avoid pushing selection-only changes
        if after["shapes"] != self._pending_before["shapes"]:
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
        def pt(t: QPoint): return int(t.x()), int(t.y())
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
        return {"shapes": data, "selected": sel_idx}

    def _restore_state(self, snapshot: Dict[str, Any]) -> None:
        """Restore shapes and selection from a snapshot."""
        from core.primitives import Line, Rect, Circle  # local import to avoid cycles
        def qpt(t): return QPoint(int(t[0]), int(t[1]))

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
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self._serialize_state(), f, ensure_ascii=False, indent=2)

    def load_from_file(self, path: str) -> None:
        """Load scene from a JSON file (replaces current shapes)."""
        with open(path, "r", encoding="utf-8") as f:
            snapshot = json.load(f)
        self._restore_state(snapshot)
        self.update()