import math

import numpy as np
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen

from .common_3d import Base3DPanel, Base3DRenderer


def lerp(a, b, t):
    return a + (b - a) * t


class ConeRenderer(Base3DRenderer):
    """
    Renders a 3D cone representing the HSV Color Model.
    - Apex (bottom): Black (Value = 0)
    - Base (top): Full color wheel
    - Angle: Hue (H)
    - Radius: Saturation (S)
    - Height: Value (V)
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.segments = 32

        # Define the Apex (V=0, Black)
        self.apex = np.array([0, -1, 0])
        self.apex_color = QColor.fromHsvF(0.0, 0.0, 0.0)

        self.base_vertices = []
        self.base_colors = []

        # Generate base vertices circle
        for i in range(self.segments):
            angle_rad = (i / self.segments) * 2 * math.pi

            # --- HSV Color Mapping ---
            h_float = i / self.segments  # Hue (0-1) depends on angle
            s_float = 1.0  # Saturation is max at the outer rim
            v_float = 1.0  # Value is max at the top (base)

            x = math.cos(angle_rad)
            z = math.sin(angle_rad)
            y = 1.0

            self.base_vertices.append([x, y, z])
            self.base_colors.append(QColor.fromHsvF(h_float, s_float, v_float))

        self.base_vertices = np.array(self.base_vertices)

    def render(self, qp: QPainter, width: int, height: int):
        qp.setRenderHint(QPainter.Antialiasing)

        # Determine view layout
        if self.separate_view:
            cx_model = width * 0.25
            cx_slice = width * 0.75
            scale = min(width / 2, height) * 0.4
        else:
            cx_model = width / 2
            cx_slice = width / 2
            scale = min(width, height) * 0.4

        cy = height / 2

        # Rotation and Projection
        rot_mat = self._get_rotation_matrix()
        rotated_apex = self.apex @ rot_mat.T
        rotated_base_verts = self.base_vertices @ rot_mat.T

        projected_apex = self._project_points([rotated_apex], scale, cx_model, cy)[0]
        projected_base_verts = self._project_points(rotated_base_verts, scale, cx_model, cy)

        # Sort edges for depth (Z-buffer/Painter's algorithm approximation)
        edge_with_z = []

        # Side edges (Apex to Base)
        for i in range(self.segments):
            v_base = rotated_base_verts[i]
            avg_z = (rotated_apex[2] + v_base[2]) / 2.0
            edge_with_z.append((avg_z, "side", i))

        # Base edges (Circle rim)
        for i in range(self.segments):
            i_next = (i + 1) % self.segments
            v1 = rotated_base_verts[i]
            v2 = rotated_base_verts[i_next]
            avg_z = (v1[2] + v2[2]) / 2.0
            edge_with_z.append((avg_z, "base", i))

        edge_with_z.sort()

        # Draw all edges
        for _, type, i in edge_with_z:
            if type == "side":
                p1 = projected_apex
                p2 = projected_base_verts[i]
                c1 = self.apex_color
                c2 = self.base_colors[i]
                pen_width = 3
            else:
                i_next = (i + 1) % self.segments
                p1 = projected_base_verts[i]
                p2 = projected_base_verts[i_next]
                c1 = self.base_colors[i]
                c2 = self.base_colors[i_next]
                pen_width = 3

            # Interpolate color along the edge (Visualizing Saturation/Value change)
            grad = QLinearGradient(p1, p2)
            grad.setColorAt(0, c1)
            grad.setColorAt(1, c2)
            pen = QPen(grad, pen_width)
            qp.setPen(pen)
            qp.drawLine(p1, p2)

        # Draw Cross-section
        self._draw_slice(qp, rot_mat, scale, cx_slice, cy)

    def _draw_slice(self, qp: QPainter, rot_mat: np.ndarray, scale: float, cx: float, cy: float):
        """
        Renders the cross-section at height `y_slice`.
        In an HSV cone:
        - Height corresponds to Value (Brightness).
        - Radius corresponds to Saturation.
        """
        y_slice = lerp(-1.0, 1.0, self.slice_t)

        # Calculate Saturation/Value for this height slice
        r_slice = (y_slice + 1.0) / 2.0  # Radius grows as we go up
        v_float = r_slice  # Value corresponds to height

        slice_verts_3d = []
        slice_colors = []
        for i in range(self.segments):
            angle_rad = (i / self.segments) * 2 * math.pi

            # Hue depends on angle, Saturation/Value depend on slice height
            h_float = i / self.segments
            s_float = r_slice

            x = r_slice * math.cos(angle_rad)
            z = r_slice * math.sin(angle_rad)

            slice_verts_3d.append([x, y_slice, z])
            slice_colors.append(QColor.fromHsvF(h_float, s_float, v_float))

        rotated_slice_verts = np.array(slice_verts_3d) @ rot_mat.T
        projected_slice_verts = self._project_points(rotated_slice_verts, scale, cx, cy)

        # Draw the circular slice
        for i in range(self.segments):
            i_next = (i + 1) % self.segments

            p1 = projected_slice_verts[i]
            p2 = projected_slice_verts[i_next]
            c1 = slice_colors[i]
            c2 = slice_colors[i_next]

            grad = QLinearGradient(p1, p2)
            grad.setColorAt(0, c1)
            grad.setColorAt(1, c2)

            pen = QPen(grad, 5)
            qp.setPen(pen)
            qp.drawLine(p1, p2)


class ConePanel(Base3DPanel):
    def __init__(self, parent=None) -> None:
        super().__init__(
            renderer_class=ConeRenderer,
            title="HSV Cone",
            slice_label="Cross-section (Height)",
            parent=parent,
        )
