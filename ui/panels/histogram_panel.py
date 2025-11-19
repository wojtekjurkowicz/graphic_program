import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import core.histogram_algo as ha


class HistogramPanel(QWidget):
    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas

        main_layout = QVBoxLayout(self)

        # --- A. Histogram Operations ---
        hist_group = QGroupBox("a. Histogram Operations")
        hist_layout = QVBoxLayout(hist_group)

        self.btn_stretch = QPushButton("Histogram Stretching")
        self.btn_equalize = QPushButton("Histogram Equalization")

        hist_layout.addWidget(self.btn_stretch)
        hist_layout.addWidget(self.btn_equalize)
        main_layout.addWidget(hist_group)

        # --- B. Binarization ---
        bin_group = QGroupBox("b. Binarization (Thresholding)")
        bin_layout = QVBoxLayout(bin_group)

        # 1. Ręczna (Manual)
        manual_layout = QVBoxLayout()
        manual_layout.addWidget(QLabel("1. Manual Threshold:"))

        control_row = QHBoxLayout()
        self.thresh_slider = QSlider(Qt.Horizontal)
        self.thresh_slider.setRange(0, 255)
        self.thresh_slider.setValue(128)

        self.thresh_spin = QSpinBox()
        self.thresh_spin.setRange(0, 255)
        self.thresh_spin.setValue(128)

        # Sync slider and spinbox
        self.thresh_slider.valueChanged.connect(self.thresh_spin.setValue)
        self.thresh_spin.valueChanged.connect(self.thresh_slider.setValue)

        control_row.addWidget(self.thresh_slider)
        control_row.addWidget(self.thresh_spin)
        manual_layout.addLayout(control_row)

        self.btn_manual = QPushButton("Apply Manual")
        manual_layout.addWidget(self.btn_manual)

        bin_layout.addLayout(manual_layout)

        bin_layout.addSpacing(10)
        bin_layout.addWidget(QLabel("Automated Methods:"))

        # 2. Percent Black Selection
        perc_layout = QHBoxLayout()
        self.btn_percent = QPushButton("2. Percent Black")
        self.perc_input = QDoubleSpinBox()
        self.perc_input.setRange(0.0, 1.0)
        self.perc_input.setSingleStep(0.05)
        self.perc_input.setValue(0.5)  # 50%
        self.perc_input.setPrefix("Black %: ")

        perc_layout.addWidget(self.perc_input)
        perc_layout.addWidget(self.btn_percent)
        bin_layout.addLayout(perc_layout)

        # 3. Mean Iterative
        self.btn_iterative = QPushButton("3. Mean Iterative Selection")
        bin_layout.addWidget(self.btn_iterative)

        main_layout.addWidget(bin_group)
        main_layout.addStretch(1)

        # --- Connections ---
        self.btn_stretch.clicked.connect(self._apply_stretch)
        self.btn_equalize.clicked.connect(self._apply_equalize)

        self.btn_manual.clicked.connect(self._apply_manual)
        # Podgląd na żywo przy przesuwaniu suwaka (opcjonalne, może być wolne dla dużych zdjęć)
        self.thresh_slider.sliderReleased.connect(self._apply_manual)

        self.btn_percent.clicked.connect(self._apply_percent_black)
        self.btn_iterative.clicked.connect(self._apply_iterative)

    def _get_img_array(self):
        if not self.canvas.image:
            return None
        img = self.canvas.image
        if img.format() != QImage.Format.Format_RGB888:
            img = img.convertToFormat(QImage.Format.Format_RGB888)
        w, h = img.width(), img.height()
        ptr = img.constBits()
        arr = np.array(ptr).reshape(h, w, 3)
        return arr.copy()

    def _update_canvas(self, new_arr):
        h, w, c = new_arr.shape
        self._data_buffer = new_arr.astype(np.uint8).tobytes()
        qimg = QImage(self._data_buffer, w, h, w * 3, QImage.Format.Format_RGB888)
        self.canvas.set_image(qimg.copy())

    # --- Actions ---

    def _apply_stretch(self):
        arr = self._get_img_array()
        if arr is None:
            return
        res = ha.histogram_stretching(arr)
        self._update_canvas(res)

    def _apply_equalize(self):
        arr = self._get_img_array()
        if arr is None:
            return
        res = ha.histogram_equalization(arr)
        self._update_canvas(res)

    def _apply_manual(self):
        arr = self._get_img_array()
        if arr is None:
            return
        t = self.thresh_spin.value()
        res = ha.apply_threshold(arr, t)
        self._update_canvas(res)

    def _apply_percent_black(self):
        arr = self._get_img_array()
        if arr is None:
            return
        p = self.perc_input.value()
        # Oblicz próg
        t = ha.threshold_percent_black(arr, p)
        print(f"Percent Black ({p * 100}%): Calculated Threshold = {t}")
        # Zastosuj
        self.thresh_spin.setValue(t)  # Aktualizuj GUI
        res = ha.apply_threshold(arr, t)
        self._update_canvas(res)

    def _apply_iterative(self):
        arr = self._get_img_array()
        if arr is None:
            return
        # Oblicz próg
        t = ha.threshold_mean_iterative(arr)
        print(f"Mean Iterative: Calculated Threshold = {t}")
        # Zastosuj
        self.thresh_spin.setValue(t)
        res = ha.apply_threshold(arr, t)
        self._update_canvas(res)
