from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIntValidator, QPalette
from PySide6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSlider,
    QVBoxLayout,
    QWidget,
)


class ColorSlider(QWidget):
    """
    A compound widget containing a Label, a Slider, and a LineEdit.

    Ensures two-way synchronization:
    - Moving the slider updates the text.
    - Typing text updates the slider position.
    """

    valueChanged = Signal(int)

    def __init__(self, label: str, max_val: int = 255, parent=None):
        super().__init__(parent)
        self.max_val = max_val
        self._block_signals = False

        self.label = QLabel(label)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, self.max_val)

        self.line_edit = QLineEdit()
        self.line_edit.setValidator(QIntValidator(0, self.max_val))
        self.line_edit.setFixedWidth(40)

        layout = QGridLayout(self)
        layout.addWidget(self.label, 0, 0)
        layout.addWidget(self.slider, 0, 1)
        layout.addWidget(self.line_edit, 0, 2)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setColumnStretch(1, 1)

        # Connect signals for bi-directional updates
        self.slider.valueChanged.connect(self._on_slider_changed)
        self.line_edit.textChanged.connect(self._on_edit_changed)

    def _on_slider_changed(self, value: int):
        """Handle slider movement -> update text."""
        if self._block_signals:
            return

        self._block_signals = True
        self.line_edit.setText(str(value))
        self._block_signals = False
        self.valueChanged.emit(value)

    def _on_edit_changed(self, text: str):
        """Handle text input -> update slider."""
        if self._block_signals:
            return

        value = 0
        if text.isdigit():
            value = int(text)

        self._block_signals = True
        self.slider.setValue(value)
        self._block_signals = False
        self.valueChanged.emit(value)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, value: int):
        """Sets the value programmatically, updating both UI elements."""
        self._block_signals = True
        self.slider.setValue(value)
        self.line_edit.setText(str(value))
        self._block_signals = False


class ColorPanel(QWidget):
    """
    Dockable panel that provides real-time conversion between RGB and CMYK color models.

    - Changing RGB sliders updates CMYK sliders automatically.
    - Changing CMYK sliders updates RGB sliders automatically.
    - Displays a live color preview.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._block_updates = False

        main_layout = QVBoxLayout(self)

        # Color Preview Box
        self.preview = QWidget()
        self.preview.setMinimumHeight(80)
        self.preview.setAutoFillBackground(True)
        self._set_preview_color(0, 0, 0)
        main_layout.addWidget(self.preview)

        # Group 1: RGB Inputs (0-255)
        rgb_group = QGroupBox("RGB (0-255)")
        rgb_layout = QFormLayout(rgb_group)
        self.rgb_r = ColorSlider("R")
        self.rgb_g = ColorSlider("G")
        self.rgb_b = ColorSlider("B")
        rgb_layout.addRow(self.rgb_r)
        rgb_layout.addRow(self.rgb_g)
        rgb_layout.addRow(self.rgb_b)
        main_layout.addWidget(rgb_group)

        # Group 2: CMYK Inputs (0-100)
        cmyk_group = QGroupBox("CMYK (0-100)")
        cmyk_layout = QFormLayout(cmyk_group)
        self.cmyk_c = ColorSlider("C", 100)
        self.cmyk_m = ColorSlider("M", 100)
        self.cmyk_y = ColorSlider("Y", 100)
        self.cmyk_k = ColorSlider("K", 100)
        cmyk_layout.addRow(self.cmyk_c)
        cmyk_layout.addRow(self.cmyk_m)
        cmyk_layout.addRow(self.cmyk_y)
        cmyk_layout.addRow(self.cmyk_k)
        main_layout.addWidget(cmyk_group)

        main_layout.addStretch(1)

        # Connect signals for Real-Time Conversion
        self.rgb_r.valueChanged.connect(self._update_from_rgb)
        self.rgb_g.valueChanged.connect(self._update_from_rgb)
        self.rgb_b.valueChanged.connect(self._update_from_rgb)

        self.cmyk_c.valueChanged.connect(self._update_from_cmyk)
        self.cmyk_m.valueChanged.connect(self._update_from_cmyk)
        self.cmyk_y.valueChanged.connect(self._update_from_cmyk)
        self.cmyk_k.valueChanged.connect(self._update_from_cmyk)

        # Initialize state
        self._update_from_rgb()

    def _set_preview_color(self, r: int, g: int, b: int):
        pal = self.preview.palette()
        pal.setColor(QPalette.Window, QColor(r, g, b))
        self.preview.setPalette(pal)

    def _update_from_rgb(self):
        if self._block_updates:
            return

        r = self.rgb_r.value()
        g = self.rgb_g.value()
        b = self.rgb_b.value()

        self._set_preview_color(r, g, b)

        # Normalize RGB to 0..1
        rf = r / 255.0
        gf = g / 255.0
        bf = b / 255.0

        # Calculate Key (Black)
        k = 1.0 - max(rf, gf, bf)
        kf = 1.0 - k

        # Calculate Cyan, Magenta, Yellow
        if kf == 0:
            c, m, y = 0.0, 0.0, 0.0
        else:
            c = (1.0 - rf - k) / kf
            m = (1.0 - gf - k) / kf
            y = (1.0 - bf - k) / kf

        # Update CMYK sliders without triggering recursive signals
        self._block_updates = True
        self.cmyk_c.setValue(int(c * 100))
        self.cmyk_m.setValue(int(m * 100))
        self.cmyk_y.setValue(int(y * 100))
        self.cmyk_k.setValue(int(k * 100))
        self._block_updates = False

    def _update_from_cmyk(self):
        if self._block_updates:
            return

        # Normalize CMYK to 0..1
        cf = self.cmyk_c.value() / 100.0
        mf = self.cmyk_m.value() / 100.0
        yf = self.cmyk_y.value() / 100.0
        kf = self.cmyk_k.value() / 100.0

        # Convert to RGB
        r = 255.0 * (1.0 - cf) * (1.0 - kf)
        g = 255.0 * (1.0 - mf) * (1.0 - kf)
        b = 255.0 * (1.0 - yf) * (1.0 - kf)

        self._set_preview_color(int(r), int(g), int(b))

        # Update RGB sliders without triggering recursive signals
        self._block_updates = True
        self.rgb_r.setValue(int(r))
        self.rgb_g.setValue(int(g))
        self.rgb_b.setValue(int(b))
        self._block_updates = False
