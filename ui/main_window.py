"""
Main application window for the Graphics Editor.

This window contains:
- A central drawing canvas.
- A toolbar with drawing tools and actions.
"""

from PySide6.QtWidgets import QMainWindow, QToolBar, QDockWidget, QFileDialog, QMessageBox
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtCore import Qt
from .canvas import Canvas
from .tools import ToolKind
from ui.panels.primitive_panel import PrimitivePanel


class MainWindow(QMainWindow):
    """Main window that hosts the drawing canvas and toolbar."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Computer Graphics - Task 1")
        self.resize(900, 700)

        # Central drawing area
        self.canvas = Canvas(self)
        self.setCentralWidget(self.canvas)

        # Initialize toolbar with actions
        self._create_toolbar()
        self._create_primitive_dock()
        self._create_file_menu()

    def _create_toolbar(self) -> None:
        """Create the main toolbar and connect actions to the canvas."""
        toolbar = QToolBar("Tools", self)
        self.addToolBar(Qt.TopToolBarArea, toolbar)

        # --- Tool selection actions ---
        act_select  = QAction("Select", self)
        act_line    = QAction("Line", self)
        act_rect    = QAction("Rectangle", self)
        act_circ    = QAction("Circle", self)

        act_select.triggered.connect(lambda:    self.canvas.set_tool(ToolKind.SELECT))
        act_line.triggered.connect(lambda:      self.canvas.set_tool(ToolKind.LINE))
        act_rect.triggered.connect(lambda:      self.canvas.set_tool(ToolKind.RECT))
        act_circ.triggered.connect(lambda:      self.canvas.set_tool(ToolKind.CIRCLE))

        toolbar.addAction(act_select)
        toolbar.addAction(act_line)
        toolbar.addAction(act_rect)
        toolbar.addAction(act_circ)
        toolbar.addSeparator()

        # --- Clear canvas action ---
        clear_action = QAction("Clear", self)
        clear_action.triggered.connect(self.canvas.clear)
        toolbar.addAction(clear_action)

    def _create_primitive_dock(self) -> None:
        dock = QDockWidget("Primitives", self)
        dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        dock.setObjectName("Dock_Primitives")
        dock.setWidget(PrimitivePanel(self.canvas, self))
        self.addDockWidget(Qt.LeftDockWidgetArea, dock)

    def _create_file_menu(self) -> None:
        m = self.menuBar().addMenu("&File")

        act_open = m.addAction("Open")
        act_save = m.addAction("Save As")

        def do_open():
            path, _ = QFileDialog.getOpenFileName(self, "Open scene", filter="Scene JSON (*.json);;All (*)")
            if not path: return
            try:
                self.canvas.load_from_file(path)
            except Exception as e:
                QMessageBox.critical(self, "Open failed", str(e))

        def do_save():
            path, _ = QFileDialog.getSaveFileName(self, "Save scene as", filter="Scene JSON (*.json)")
            if not path: return
            try:
                self.canvas.save_to_file(path if path.endswith(".json") else path + ".json")
            except Exception as e:
                QMessageBox.critical(self, "Save failed", str(e))

        act_open.triggered.connect(do_open)
        act_save.triggered.connect(do_save)