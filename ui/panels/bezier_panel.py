from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.primitives import Bezier
from ui.tools import ToolKind


class BezierPanel(QWidget):
    def __init__(self, canvas, parent=None) -> None:
        super().__init__(parent)
        self.canvas = canvas
        self._block_signals = False

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)

        # Stopień rysowanej krzywej
        create_group = QGroupBox("Create New Curve")
        create_layout = QVBoxLayout(create_group)

        deg_row = QHBoxLayout()
        deg_row.addWidget(QLabel("Degree:"))
        self.degree_spin = QSpinBox()
        self.degree_spin.setRange(1, 20)
        self.degree_spin.setValue(3)
        deg_row.addWidget(self.degree_spin)
        create_layout.addLayout(deg_row)

        self.btn_start_draw = QPushButton("Start Drawing")
        create_layout.addWidget(self.btn_start_draw)

        main_layout.addWidget(create_group)

        # Punkty charakterystyczne można modyfikować przy pomocy pól tekstowych
        edit_group = QGroupBox("Edit Selected Curve")
        self.edit_layout = QVBoxLayout(edit_group)

        self.points_scroll = QScrollArea()
        self.points_scroll.setWidgetResizable(True)
        self.points_container = QWidget()
        self.points_form = QFormLayout(self.points_container)
        self.points_scroll.setWidget(self.points_container)

        self.edit_layout.addWidget(self.points_scroll)
        main_layout.addWidget(edit_group)

        self.btn_start_draw.clicked.connect(self._start_drawing)

        if hasattr(self.canvas, "selection_changed"):
            self.canvas.selection_changed.connect(self._on_selection_changed)

    def _start_drawing(self):
        degree = self.degree_spin.value()
        self.canvas.set_tool(ToolKind.BEZIER, degree=degree)

        if hasattr(self.canvas.tool, "set_degree"):
            self.canvas.tool.set_degree(degree)

    def _on_selection_changed(self):
        if self._block_signals:
            return

        while self.points_form.count():
            child = self.points_form.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        shape = self.canvas.selected
        if not isinstance(shape, Bezier):
            lbl = QLabel("Select a Bezier curve\nto edit points.")
            lbl.setAlignment(Qt.AlignCenter)
            self.points_form.addRow(lbl)
            return

        for i, pt in enumerate(shape.points):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)

            x_edit = QLineEdit(str(pt.x()))
            x_edit.setValidator(QIntValidator(-10000, 10000))
            x_edit.setFixedWidth(50)

            y_edit = QLineEdit(str(pt.y()))
            y_edit.setValidator(QIntValidator(-10000, 10000))
            y_edit.setFixedWidth(50)

            x_edit.editingFinished.connect(
                lambda idx=i, xe=x_edit, ye=y_edit: self._update_shape_from_ui(idx, xe, ye)
            )
            y_edit.editingFinished.connect(
                lambda idx=i, xe=x_edit, ye=y_edit: self._update_shape_from_ui(idx, xe, ye)
            )

            row_layout.addWidget(QLabel(f"P{i}:"))
            row_layout.addWidget(QLabel("X"))
            row_layout.addWidget(x_edit)
            row_layout.addWidget(QLabel("Y"))
            row_layout.addWidget(y_edit)

            self.points_form.addRow(row_widget)

    def _update_shape_from_ui(self, idx, x_edit, y_edit):
        # Zmiany na ekranie można obserwować na bieżąco
        shape = self.canvas.selected
        if not isinstance(shape, Bezier):
            return

        try:
            x = int(x_edit.text())
            y = int(y_edit.text())

            shape.points[idx] = QPoint(x, y)
            self.canvas.update()
        except ValueError:
            pass
