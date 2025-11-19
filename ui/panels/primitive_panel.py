"""
PrimitivePanel: dockable panel with text fields to create and edit primitives.

Features:
- Tabs for Line, Rectangle, Circle.
- "Draw" -> creates a new primitive from fields.
- "Apply to selection" -> updates currently selected primitive (if same type).
- "Sync from selection" -> fills fields from the selected shape.
"""

from PySide6.QtCore import QPoint
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.primitives import Circle, Line, Rect


def _int_field(placeholder: str) -> QLineEdit:
    """Helper to create a line edit that only accepts integers."""
    le = QLineEdit()
    le.setPlaceholderText(placeholder)
    le.setValidator(QIntValidator(-100000, 100000))
    return le


class PrimitivePanel(QWidget):
    """
    UI Controller for vector primitives.

    Allows the user to manually enter coordinates to draw shapes,
    or modify the coordinates of an existing selected shape.
    """

    def __init__(self, canvas, parent=None) -> None:
        super().__init__(parent)
        self.canvas = canvas
        self.tabs = QTabWidget(self)

        # ---- Line (x1, y1, x2, y2) ----
        self.l_x1 = _int_field("x1")
        self.l_y1 = _int_field("y1")
        self.l_x2 = _int_field("x2")
        self.l_y2 = _int_field("y2")
        self._add_tab(
            "Line",
            [("x1", self.l_x1), ("y1", self.l_y1), ("x2", self.l_x2), ("y2", self.l_y2)],
            self._draw_line,
            self._apply_line,
            self._sync_line,
        )

        # ---- Rectangle (x0, y0, x1, y1) ----
        self.r_x0 = _int_field("x0")
        self.r_y0 = _int_field("y0")
        self.r_x1 = _int_field("x1")
        self.r_y1 = _int_field("y1")
        self._add_tab(
            "Rectangle",
            [("x0", self.r_x0), ("y0", self.r_y0), ("x1", self.r_x1), ("y1", self.r_y1)],
            self._draw_rect,
            self._apply_rect,
            self._sync_rect,
        )

        # ---- Circle (cx,cy,r) ----
        self.c_cx = _int_field("cx")
        self.c_cy = _int_field("cy")
        self.c_r = _int_field("r")
        self._add_tab(
            "Circle",
            [("cx", self.c_cx), ("cy", self.c_cy), ("r", self.c_r)],
            self._draw_circle,
            self._apply_circle,
            self._sync_circle,
        )

        lay = QVBoxLayout(self)
        lay.addWidget(self.tabs)
        lay.setContentsMargins(6, 6, 6, 6)

        # Auto-update panel when selection changes on canvas
        if hasattr(self.canvas, "selection_changed"):
            self.canvas.selection_changed.connect(self._sync_active_tab_from_selection)

    # ---------- UI helpers ----------
    def _add_tab(self, title: str, rows, draw_cb, apply_cb, sync_cb) -> None:
        """Helper to construct a standard tab with input fields and buttons."""
        w = QWidget()

        form = QFormLayout()
        for label, field in rows:
            form.addRow(label, field)

        btn_box = QHBoxLayout()
        btn_draw = QPushButton("Draw")
        btn_apply = QPushButton("Apply to selection")
        btn_sync = QPushButton("Sync from selection")
        btn_box.addWidget(btn_draw)
        btn_box.addWidget(btn_apply)
        btn_box.addWidget(btn_sync)

        col = QVBoxLayout()
        col.addLayout(form)
        col.addLayout(btn_box)
        col.addStretch(1)

        w.setLayout(col)

        btn_draw.clicked.connect(draw_cb)
        btn_apply.clicked.connect(apply_cb)
        btn_sync.clicked.connect(sync_cb)

        self.tabs.addTab(w, title)

    @staticmethod
    def _val(le: QLineEdit, default: int = 0) -> int:
        txt = le.text().strip()
        return int(txt) if txt not in ("", "-") else default

    def _warn(self, msg: str):
        QMessageBox.warning(self, "Invalid parameters", msg)

    # ---------- Line Operations ----------
    def _draw_line(self):
        x1 = self._val(self.l_x1)
        y1 = self._val(self.l_y1)
        x2 = self._val(self.l_x2)
        y2 = self._val(self.l_y2)
        self.canvas.add_shape(Line(QPoint(x1, y1), QPoint(x2, y2)))

    def _apply_line(self):
        s = self.canvas.selected
        if not isinstance(s, Line):
            return self._warn("Select a Line first.")
        x1 = self._val(self.l_x1)
        y1 = self._val(self.l_y1)
        x2 = self._val(self.l_x2)
        y2 = self._val(self.l_y2)
        self.canvas.history_begin()
        s.p0 = QPoint(x1, y1)
        s.p1 = QPoint(x2, y2)
        self.canvas.history_end_if_changed("Panel edit")
        self.canvas.update()

    def _sync_line(self):
        s = self.canvas.selected
        if not isinstance(s, Line):
            return
        self.l_x1.setText(str(s.p0.x()))
        self.l_y1.setText(str(s.p0.y()))
        self.l_x2.setText(str(s.p1.x()))
        self.l_y2.setText(str(s.p1.y()))

    # ---------- Rectangle Operations ----------
    def _draw_rect(self):
        x0 = self._val(self.r_x0)
        y0 = self._val(self.r_y0)
        x1 = self._val(self.r_x1)
        y1 = self._val(self.r_y1)
        self.canvas.add_shape(Rect(QPoint(x0, y0), QPoint(x1, y1)))

    def _apply_rect(self):
        s = self.canvas.selected
        if not isinstance(s, Rect):
            return self._warn("Select a Rectangle first.")
        x0 = self._val(self.r_x0)
        y0 = self._val(self.r_y0)
        x1 = self._val(self.r_x1)
        y1 = self._val(self.r_y1)
        self.canvas.history_begin()
        s.p0 = QPoint(x0, y0)
        s.p1 = QPoint(x1, y1)
        self.canvas.history_end_if_changed("Panel edit")
        self.canvas.update()

    def _sync_rect(self):
        s = self.canvas.selected
        if not isinstance(s, Rect):
            return
        self.r_x0.setText(str(s.p0.x()))
        self.r_y0.setText(str(s.p0.y()))
        self.r_x1.setText(str(s.p1.x()))
        self.r_y1.setText(str(s.p1.y()))

    # ---------- Circle Operations ----------
    def _draw_circle(self):
        cx = self._val(self.c_cx)
        cy = self._val(self.c_cy)
        r = abs(self._val(self.c_r))
        center = QPoint(cx, cy)
        edge = QPoint(cx + r, cy)
        self.canvas.add_shape(Circle(center, edge))

    def _apply_circle(self):
        s = self.canvas.selected
        if not isinstance(s, Circle):
            return self._warn("Select a Circle first.")
        cx = self._val(self.c_cx)
        cy = self._val(self.c_cy)
        r = abs(self._val(self.c_r))
        center = QPoint(cx, cy)
        edge = QPoint(cx + r, cy)
        self.canvas.history_begin()
        s.center = center
        s.edge = edge
        self.canvas.history_end_if_changed("Panel edit")
        self.canvas.update()

    def _sync_circle(self):
        s = self.canvas.selected
        if not isinstance(s, Circle):
            return
        cx, cy = s.center.x(), s.center.y()
        dx, dy = s.edge.x() - cx, s.edge.y() - cy
        r = int((dx * dx + dy * dy) ** 0.5)
        self.c_cx.setText(str(cx))
        self.c_cy.setText(str(cy))
        self.c_r.setText(str(r))

    # ---------- Sync Logic ----------
    def _sync_active_tab_from_selection(self):
        """Called automatically when selection changes to update the active tab's fields."""
        idx = self.tabs.currentIndex()
        if idx == 0:
            self._sync_line()
        elif idx == 1:
            self._sync_rect()
        elif idx == 2:
            self._sync_circle()
