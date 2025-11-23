"""
Main application window for the Graphics Editor.

This window acts as the central controller, managing:
- The central drawing canvas (Raster and Vector modes).
- Toolbars for primitive selection.
- Dockable panels for advanced features (Color Cube, Cone, Image Processing).
- File I/O operations.
"""

import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QToolBar,
)

from core.image_loader import load_image
from ui.panels.bezier_panel import BezierPanel
from ui.panels.color_panel import ColorPanel
from ui.panels.cone_panel import ConePanel
from ui.panels.cube_panel import CubePanel
from ui.panels.histogram_panel import HistogramPanel
from ui.panels.image_processing_panel import ImageProcessingPanel
from ui.panels.primitive_panel import PrimitivePanel

from .canvas import Canvas, CanvasMode
from .tools import ToolKind


class MainWindow(QMainWindow):
    """
    Main window class that hosts the drawing canvas and orchestrates
    interaction between different UI panels and the rendering engine.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Computer Graphics - Task 1 to 5")
        self.setGeometry(100, 100, 1200, 800)

        # Central drawing area
        self.canvas = Canvas(self)
        self.setCentralWidget(self.canvas)

        self.current_drawing_primitive = None

        # Initialize toolbar with actions
        self._create_toolbar()
        self._create_primitive_dock()

        self._create_color_dock()
        self._create_cube_dock()
        self._create_cone_dock()

        self._create_image_processing_dock()
        self._create_histogram_dock()
        self._create_bezier_dock()

        self._create_file_menu()

        # Group docks into tabs for better space management
        self.tabifyDockWidget(self.primitive_dock, self.color_dock)
        self.tabifyDockWidget(self.primitive_dock, self.bezier_dock)
        self.tabifyDockWidget(self.color_dock, self.cube_dock)
        self.tabifyDockWidget(self.cube_dock, self.cone_dock)
        self.tabifyDockWidget(self.img_proc_dock, self.hist_dock)

        self.primitive_dock.raise_()

        self._set_ui_mode(is_raster=False)

    def _create_toolbar(self) -> None:
        """Create the main toolbar and connect actions to the canvas."""
        self.tool_toolbar = QToolBar("Tools", self)
        self.addToolBar(Qt.TopToolBarArea, self.tool_toolbar)

        # --- Tool selection actions ---
        act_select = QAction("Select", self)
        act_line = QAction("Line", self)
        act_rect = QAction("Rectangle", self)
        act_circ = QAction("Circle", self)

        act_select.triggered.connect(lambda: self.canvas.set_tool(ToolKind.SELECT))
        act_line.triggered.connect(lambda: self.canvas.set_tool(ToolKind.LINE))
        act_rect.triggered.connect(lambda: self.canvas.set_tool(ToolKind.RECT))
        act_circ.triggered.connect(lambda: self.canvas.set_tool(ToolKind.CIRCLE))

        self.tool_toolbar.addAction(act_select)
        self.tool_toolbar.addAction(act_line)
        self.tool_toolbar.addAction(act_rect)
        self.tool_toolbar.addAction(act_circ)
        self.tool_toolbar.addSeparator()

        # --- Clear canvas action ---
        clear_action = QAction("Clear", self)
        clear_action.triggered.connect(self.clear_all)
        self.tool_toolbar.addAction(clear_action)

    def _create_primitive_dock(self) -> None:
        """Initializes the dock for managing 2D vector primitives."""
        self.primitive_dock = QDockWidget("Primitives", self)
        self.primitive_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.primitive_dock.setObjectName("Dock_Primitives")
        self.primitive_dock.setWidget(PrimitivePanel(self.canvas, self))
        self.addDockWidget(Qt.LeftDockWidgetArea, self.primitive_dock)

    def _create_color_dock(self) -> None:
        """Initializes the dockable widget for the Color Model Converter (RGB/CMYK/HSV)."""
        self.color_dock = QDockWidget("Color Converter", self)
        self.color_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.color_dock.setObjectName("Dock_Color")

        self.color_dock.setWidget(ColorPanel(self))

        self.addDockWidget(Qt.LeftDockWidgetArea, self.color_dock)

    def _create_cube_dock(self) -> None:
        """Initializes the dockable widget for the RGB Cube visualization."""
        self.cube_dock = QDockWidget("RGB Cube", self)
        self.cube_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.cube_dock.setObjectName("Dock_Cube")

        self.cube_panel = CubePanel(self)
        self.cube_dock.setWidget(self.cube_panel)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.cube_dock)

        self.cube_panel.modeActivated.connect(self._on_cube_mode_activated)
        self.cube_panel.somethingChanged.connect(self.canvas.update)

    def _create_cone_dock(self) -> None:
        """Initializes the dockable widget for the HSV Cone visualization."""
        self.cone_dock = QDockWidget("HSV Cone", self)
        self.cone_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.cone_dock.setObjectName("Dock_Cone")

        self.cone_panel = ConePanel(self)
        self.cone_dock.setWidget(self.cone_panel)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.cone_dock)

        self.cone_panel.modeActivated.connect(self._on_cone_mode_activated)
        self.cone_panel.somethingChanged.connect(self.canvas.update)

    def _create_image_processing_dock(self) -> None:
        """Initializes the dock for Image Processing operations (Raster operations)."""
        self.img_proc_dock = QDockWidget("Image Processing", self)
        self.img_proc_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.img_proc_dock.setObjectName("Dock_ImgProc")

        self.img_proc_panel = ImageProcessingPanel(self.canvas, self)
        self.img_proc_dock.setWidget(self.img_proc_panel)

        self.addDockWidget(Qt.RightDockWidgetArea, self.img_proc_dock)

    def _create_histogram_dock(self) -> None:
        self.hist_dock = QDockWidget("Histogram & Binarization", self)
        self.hist_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.hist_dock.setObjectName("Dock_Hist")

        self.hist_panel = HistogramPanel(self.canvas, self)
        self.hist_dock.setWidget(self.hist_panel)

        self.addDockWidget(Qt.RightDockWidgetArea, self.hist_dock)

    def _create_bezier_dock(self) -> None:
        self.bezier_dock = QDockWidget("Bezier Curve", self)
        self.bezier_dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.bezier_dock.setObjectName("Dock_Bezier")

        self.bezier_panel = BezierPanel(self.canvas, self)
        self.bezier_dock.setWidget(self.bezier_panel)

        self.addDockWidget(Qt.RightDockWidgetArea, self.hist_dock)

    def _on_cube_mode_activated(self, active: bool):
        """Handles the activation/deactivation of the RGB Cube drawing mode."""
        if active:
            self.canvas.set_mode(CanvasMode.CUBE_DRAWING, renderer=self.cube_panel.get_renderer())
        else:
            self.canvas.set_mode(CanvasMode.SELECTION)
        self.canvas.update()

    def _on_cone_mode_activated(self, active: bool):
        """Handles the activation/deactivation of the HSV Cone drawing mode."""
        if active:
            self.canvas.set_mode(CanvasMode.CONE_DRAWING, renderer=self.cone_panel.get_renderer())
        else:
            self.canvas.set_mode(CanvasMode.SELECTION)
        self.canvas.update()

    def _create_file_menu(self) -> None:
        """Creates the File menu with Open/Save/Close actions."""
        m = self.menuBar().addMenu("&File")

        act_open = m.addAction("Open")
        act_save = m.addAction("Save As")
        m.addSeparator()
        act_close_image = m.addAction("Close Image")

        def do_open():
            """Handles opening of images (PPM/JPG) or vector scenes (JSON)."""
            file_filter = "Images (*.ppm *.jpg *.jpeg);;Vector Scene (*.json);;All (*)"
            path, _ = QFileDialog.getOpenFileName(self, "Open File", filter=file_filter)
            if not path:
                return

            try:
                if path.lower().endswith(".json"):
                    self.canvas.load_from_file(path)
                    self._set_ui_mode(is_raster=False)
                else:
                    print(f"Loading image: '{path}'...")
                    t_start = time.perf_counter()

                    # Use the high-performance loader
                    img = load_image(path)

                    t_end = time.perf_counter()
                    duration = t_end - t_start
                    print(f"Successfully loaded in {duration:.4f} seconds.")

                    self.canvas.set_image(img)
                    self._set_ui_mode(is_raster=True)
            except Exception as e:
                QMessageBox.critical(self, "Open failed", str(e))

        def do_save():
            """Handles saving the current state (Image to JPG)."""
            if not self.canvas.has_image():
                QMessageBox.warning(self, "Save failed", "No image is loaded to save.")
                return

            path, _ = QFileDialog.getSaveFileName(
                self, "Save Image As", filter="JPEG (*.jpg *.jpeg)"
            )
            if not path:
                return

            quality, ok = QInputDialog.getInt(
                self, "JPEG Quality", "Enter compression quality (1-100):", 90, 1, 100
            )
            if not ok:
                return

            try:
                if not path.lower().endswith((".jpg", ".jpeg")):
                    path += ".jpg"

                success = self.canvas.image.save(path, "JPEG", quality)
                if not success:
                    raise Exception("Failed to save image. Check file permissions.")
            except Exception as e:
                QMessageBox.critical(self, "Save failed", str(e))

        act_open.triggered.connect(do_open)
        act_save.triggered.connect(do_save)
        act_close_image.triggered.connect(self.clear_all)

    def clear_all(self):
        """Resets the canvas and the UI state."""
        self.canvas.clear()
        self._set_ui_mode(is_raster=False)
        self.canvas.set_tool(ToolKind.SELECT)

    def _set_ui_mode(self, is_raster: bool):
        """
        Toggles the UI between Raster mode (Image Processing)
        and Vector mode (Primitives).
        """
        self.canvas.is_raster_mode = is_raster

        # Enable/Disable specific toolbars based on mode
        self.tool_toolbar.setEnabled(not is_raster)
        self.primitive_dock.setEnabled(not is_raster)

        self.img_proc_dock.setEnabled(is_raster)
        self.hist_dock.setEnabled(is_raster)

        if is_raster:
            self.canvas.set_tool(ToolKind.SELECT)
