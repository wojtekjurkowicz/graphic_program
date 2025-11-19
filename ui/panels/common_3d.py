"""
Base classes for 3D rendering and UI panels.

This module provides:
- Base3DRenderer: Handles 3D transformation (rotation) and 2D projection.
- Base3DPanel: A common UI widget for toggling the 3D view and controlling the cross-section slice.
"""

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QCheckBox, QGroupBox, QPushButton, QSlider, QVBoxLayout, QWidget


def lerp(a, b, t):
    """Linear interpolation between a and b by parameter t."""
    return a + (b - a) * t


class Base3DRenderer:
    """
    Abstract base class for 3D renderers.

    Handles:
    - View rotation parameters (rot_x, rot_y).
    - Slice position (t parameter).
    - Calculation of the rotation matrix.
    - Projection of 3D points onto a 2D canvas.
    """

    def __init__(self, parent=None):
        self.rot_x = -30.0
        self.rot_y = 45.0
        self.slice_t = 0.5
        self.separate_view = False

    def set_slice_param(self, value: int):
        """Sets the normalized slice position (0.0 to 1.0) from a slider value (0-100)."""
        self.slice_t = value / 100.0

    def set_separate_view(self, state: bool):
        """Toggles between overlay mode and side-by-side mode for the cross-section."""
        self.separate_view = state

    def rotate(self, delta_x: float, delta_y: float):
        """Updates the rotation angles based on mouse movement."""
        self.rot_x += delta_x * 0.5
        self.rot_y += delta_y * 0.5

    def _get_rotation_matrix(self) -> np.ndarray:
        """
        Computes the combined 3D rotation matrix (X-axis and Y-axis).
        """
        rad_x = np.radians(self.rot_x)
        cos_x, sin_x = np.cos(rad_x), np.sin(rad_x)
        mat_x = np.array([[1, 0, 0], [0, cos_x, -sin_x], [0, sin_x, cos_x]])

        rad_y = np.radians(self.rot_y)
        cos_y, sin_y = np.cos(rad_y), np.sin(rad_y)
        mat_y = np.array([[cos_y, 0, sin_y], [0, 1, 0], [-sin_y, 0, cos_y]])
        # Matrix multiplication: Rotate Y then Rotate X
        return mat_y @ mat_x

    def _project_points(self, points_3d, scale, cx, cy) -> list[QPointF]:
        """
        Projects 3D coordinates onto the 2D screen plane (Orthographic projection).

        Args:
            points_3d: Numpy array of 3D vertices.
            scale: Zoom/Scale factor.
            cx, cy: Center offset of the viewport.
        """
        projected = []
        for v in points_3d:
            x_2d = v[0] * scale + cx
            y_2d = v[1] * scale + cy
            # Note: Z is ignored for the 2D coordinate, but used for depth sorting elsewhere
            projected.append(QPointF(x_2d, y_2d))
        return projected

    def render(self, qp: QPainter, width: int, height: int):
        """Derived classes must implement the specific drawing logic."""
        raise NotImplementedError("Subclasses must implement render()!")


class Base3DPanel(QWidget):
    """
    Shared UI panel for 3D visualizations.

    Features:
    - 'Show/Hide' button to toggle the rendering mode on the main Canvas.
    - Slider to control the cross-section (slice) position.
    - Checkbox to separate the slice view from the main object.
    """

    modeActivated = Signal(bool)
    somethingChanged = Signal()

    def __init__(
        self, renderer_class, title: str, slice_label: str = "Cross-section", parent=None
    ) -> None:
        super().__init__(parent)

        self.title = title
        self._mode_active = False

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)

        # --- Activation Section ---
        mode_group = QGroupBox(f"{self.title} Display Mode")
        mode_layout = QVBoxLayout(mode_group)

        self.activate_button = QPushButton(f"Show {self.title} on Canvas")
        mode_layout.addWidget(self.activate_button)
        main_layout.addWidget(mode_group)

        # --- Slicing Controls ---
        slice_group = QGroupBox(slice_label)
        slice_layout = QVBoxLayout(slice_group)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(50)
        slice_layout.addWidget(self.slider)

        self.separate_check = QCheckBox("Show Cross-section Beside")
        slice_layout.addWidget(self.separate_check)

        main_layout.addWidget(slice_group)

        # Instantiate the specific renderer (Cube or Cone)
        self.renderer = renderer_class()

        # Connect UI signals to the renderer and notify the Canvas
        self.slider.valueChanged.connect(self.renderer.set_slice_param)
        self.slider.valueChanged.connect(lambda: self.somethingChanged.emit())

        self.separate_check.toggled.connect(self.renderer.set_separate_view)
        self.separate_check.toggled.connect(lambda: self.somethingChanged.emit())

        self.activate_button.clicked.connect(self._toggle_mode)

        self._update_button_text()
        main_layout.addStretch(1)

    def _toggle_mode(self):
        self._mode_active = not self._mode_active
        self._update_button_text()
        self.modeActivated.emit(self._mode_active)

    def _update_button_text(self):
        if self._mode_active:
            self.activate_button.setText(f"Hide {self.title} from Canvas")
        else:
            self.activate_button.setText(f"Show {self.title} on Canvas")

    def get_renderer(self) -> Base3DRenderer:
        return self.renderer
