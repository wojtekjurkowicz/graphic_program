import numpy as np
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen

from .common_3d import Base3DPanel, Base3DRenderer


class CubeRenderer(Base3DRenderer):
    """
    Renders a rotating 3D cube where the vertices represent the corners
    of the RGB color space (Black at 0,0,0; White at 1,1,1, etc.).
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        # Define the 8 vertices of the cube in normalized 3D space (-1 to 1)
        self.vertices = np.array(
            [
                [-1, -1, -1],  # 0
                [1, -1, -1],  # 1
                [1, 1, -1],  # 2
                [-1, 1, -1],  # 3
                [-1, -1, 1],  # 4
                [1, -1, 1],  # 5
                [1, 1, 1],  # 6
                [-1, 1, 1],  # 7
            ]
        )

        # Map vertices to RGB colors (0-255)
        # The position in the cube directly corresponds to the R, G, B contribution
        self.colors = np.array(
            [
                [0, 0, 0],  # Black
                [255, 0, 0],  # Red
                [255, 255, 0],  # Yellow
                [0, 255, 0],  # Green
                [0, 0, 255],  # Blue
                [255, 0, 255],  # Magenta
                [255, 255, 255],  # White
                [0, 255, 255],  # Cyan
            ]
        )

        # Define wireframe connectivity (indices of vertices)
        self.edges = np.array(
            [
                [0, 1],
                [1, 2],
                [2, 3],
                [3, 0],  # Back face
                [4, 5],
                [5, 6],
                [6, 7],
                [7, 4],  # Front face
                [0, 4],
                [1, 5],
                [2, 6],
                [3, 7],  # Connecting edges
            ]
        )

    def render(self, qp: QPainter, width: int, height: int):
        qp.setRenderHint(QPainter.Antialiasing)

        # Determine view layout (Overlay vs Separate)
        if self.separate_view:
            cx_model = width * 0.25
            cx_slice = width * 0.75
            scale = min(width / 2, height) * 0.4
        else:
            cx_model = width / 2
            cx_slice = width / 2
            scale = min(width, height) * 0.4

        cy = height / 2

        # Apply rotation matrix
        rot_mat = self._get_rotation_matrix()
        rotated_verts = self.vertices @ rot_mat.T

        # Project 3D points to 2D screen coordinates
        projected_verts = self._project_points(rotated_verts, scale, cx_model, cy)

        # Sort edges by depth (Z-coordinate) to draw back-to-front (Painter's Algorithm)
        edge_with_z = []
        for i, (i0, i1) in enumerate(self.edges):
            avg_z = (rotated_verts[i0][2] + rotated_verts[i1][2]) / 2
            edge_with_z.append((avg_z, i))
        edge_with_z.sort()

        # Draw Edges with Color Gradients
        for _, edge_idx in edge_with_z:
            i0, i1 = self.edges[edge_idx]
            p1 = projected_verts[i0]
            p2 = projected_verts[i1]
            c1 = self.colors[i0]
            c2 = self.colors[i1]
            qc1 = QColor(c1[0], c1[1], c1[2])
            qc2 = QColor(c2[0], c2[1], c2[2])

            # Create a linear gradient along the edge to visualize color transitions
            grad = QLinearGradient(p1, p2)
            grad.setColorAt(0, qc1)
            grad.setColorAt(1, qc2)

            pen = QPen(grad, 3)
            qp.setPen(pen)
            qp.drawLine(p1, p2)

        # Draw the cross-section (Slice)
        self._draw_slice(qp, rot_mat, scale, cx_slice, cy)

    def _draw_slice(self, qp: QPainter, rot_mat: np.ndarray, scale: float, cx: float, cy: float):
        """Calculates and draws the interpolated square slice at position t."""
        t = self.slice_t

        def lerp(a, b, t):
            return a + (b - a) * t

        # Calculate the 4 corners of the slice plane via linear interpolation
        # moving from the back face to the front face
        v_b_l = lerp(self.vertices[0], self.vertices[1], t)
        v_t_l = lerp(self.vertices[3], self.vertices[2], t)
        v_b_r = lerp(self.vertices[4], self.vertices[5], t)
        v_t_r = lerp(self.vertices[7], self.vertices[6], t)
        slice_verts_3d = np.array([v_b_l, v_t_l, v_t_r, v_b_r])

        # Interpolate colors for these new vertices
        c_b_l = lerp(self.colors[0], self.colors[1], t)
        c_t_l = lerp(self.colors[3], self.colors[2], t)
        c_b_r = lerp(self.colors[4], self.colors[5], t)
        c_t_r = lerp(self.colors[7], self.colors[6], t)
        slice_colors = [c_b_l, c_t_l, c_t_r, c_b_r]

        slice_edges = [(0, 1), (1, 2), (2, 3), (3, 0)]

        # Rotate and project the slice
        rotated_slice_verts = slice_verts_3d @ rot_mat.T
        projected_slice_verts = self._project_points(rotated_slice_verts, scale, cx, cy)

        # Draw the slice edges
        for i0, i1 in slice_edges:
            p1 = projected_slice_verts[i0]
            p2 = projected_slice_verts[i1]

            c1 = slice_colors[i0]
            c2 = slice_colors[i1]

            qc1 = QColor(int(c1[0]), int(c1[1]), int(c1[2]))
            qc2 = QColor(int(c2[0]), int(c2[1]), int(c2[2]))

            grad = QLinearGradient(p1, p2)
            grad.setColorAt(0, qc1)
            grad.setColorAt(1, qc2)

            pen = QPen(grad, 5)
            qp.setPen(pen)
            qp.drawLine(p1, p2)


class CubePanel(Base3DPanel):
    def __init__(self, parent=None) -> None:
        super().__init__(renderer_class=CubeRenderer, title="RGB Cube", parent=parent)
