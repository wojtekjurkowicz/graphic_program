import time

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

import core.image_processing as ip


class ImageProcessingPanel(QWidget):
    """
    UI Panel for Raster Operations.

    Connects UI controls to high-performance Numba/NumPy algorithms in
    `image_processing.py`. Tracks and prints execution time.
    """

    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas

        main_layout = QVBoxLayout(self)

        # --- Point Operations ---
        point_group = QGroupBox("Point Operations")
        point_layout = QVBoxLayout(point_group)

        val_layout = QHBoxLayout()
        val_layout.addWidget(QLabel("Value:"))
        self.val_input = QDoubleSpinBox()
        self.val_input.setRange(-255, 255)
        self.val_input.setValue(10)
        val_layout.addWidget(self.val_input)
        point_layout.addLayout(val_layout)

        btn_layout = QHBoxLayout()
        self.btn_add = QPushButton("Add")
        self.btn_sub = QPushButton("Sub")
        self.btn_mul = QPushButton("Mult")
        self.btn_div = QPushButton("Div")
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.btn_sub)
        btn_layout.addWidget(self.btn_mul)
        btn_layout.addWidget(self.btn_div)
        point_layout.addLayout(btn_layout)

        bright_layout = QHBoxLayout()
        self.btn_bright = QPushButton("Brightness")
        bright_layout.addWidget(self.btn_bright)
        point_layout.addLayout(bright_layout)

        gray_layout = QHBoxLayout()
        self.btn_gray_avg = QPushButton("Gray (Avg)")
        self.btn_gray_lum = QPushButton("Gray (Luma)")
        gray_layout.addWidget(self.btn_gray_avg)
        gray_layout.addWidget(self.btn_gray_lum)
        point_layout.addLayout(gray_layout)

        main_layout.addWidget(point_group)

        # --- Filters & Enhancement ---
        filter_group = QGroupBox("Filters & Enhancement")
        filter_layout = QVBoxLayout(filter_group)

        self.btn_smooth = QPushButton("Smoothing (Mean 3x3)")
        self.btn_median = QPushButton("Median (3x3)")
        self.btn_sobel = QPushButton("Edge Detection (Sobel)")
        self.btn_highpass = QPushButton("High-Pass (Sharpen)")
        self.btn_gauss = QPushButton("Gaussian Blur (3x3)")

        filter_layout.addWidget(self.btn_smooth)
        filter_layout.addWidget(self.btn_median)
        filter_layout.addWidget(self.btn_sobel)
        filter_layout.addWidget(self.btn_highpass)
        filter_layout.addWidget(self.btn_gauss)

        # Custom Convolution Kernel
        custom_group = QGroupBox("Custom Kernel (3x3)")
        custom_layout = QFormLayout(custom_group)
        self.kernel_input = QLineEdit()
        self.kernel_input.setPlaceholderText("e.g. 0,-1,0,-1,5,-1,0,-1,0")
        self.kernel_input.setText("0,-1,0,-1,5,-1,0,-1,0")
        self.btn_custom = QPushButton("Apply Custom")

        custom_layout.addRow("Values (row-wise):", self.kernel_input)
        custom_layout.addRow(self.btn_custom)
        filter_layout.addWidget(custom_group)

        main_layout.addWidget(filter_group)
        main_layout.addStretch(1)

        # Connections
        self.btn_add.clicked.connect(lambda: self._apply_point_op(0))
        self.btn_sub.clicked.connect(lambda: self._apply_point_op(1))
        self.btn_mul.clicked.connect(lambda: self._apply_point_op(2))
        self.btn_div.clicked.connect(lambda: self._apply_point_op(3))
        self.btn_bright.clicked.connect(lambda: self._apply_point_op(4))

        self.btn_gray_avg.clicked.connect(self._apply_gray_avg)
        self.btn_gray_lum.clicked.connect(self._apply_gray_lum)

        self.btn_smooth.clicked.connect(self._apply_smooth)
        self.btn_median.clicked.connect(self._apply_median)
        self.btn_sobel.clicked.connect(self._apply_sobel)
        self.btn_highpass.clicked.connect(self._apply_highpass)
        self.btn_gauss.clicked.connect(self._apply_gauss)
        self.btn_custom.clicked.connect(self._apply_custom)

    def _get_img_array(self):
        """Retrieves image from canvas as RGB888 numpy array."""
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
        """Updates canvas with the modified numpy array."""
        h, w, c = new_arr.shape
        self._data_buffer = new_arr.astype(np.uint8).tobytes()
        qimg = QImage(self._data_buffer, w, h, w * 3, QImage.Format.Format_RGB888)
        self.canvas.set_image(qimg.copy())

    # --- Event Handlers ---

    def _apply_point_op(self, op_type):
        arr = self._get_img_array()
        if arr is None:
            return
        val = self.val_input.value()
        res = ip.apply_point_operation(arr, val, op_type)
        self._update_canvas(res)

    def _apply_gray_avg(self):
        arr = self._get_img_array()
        if arr is None:
            return
        res = ip.to_grayscale_avg(arr)
        self._update_canvas(res)

    def _apply_gray_lum(self):
        arr = self._get_img_array()
        if arr is None:
            return
        res = ip.to_grayscale_luma(arr)
        self._update_canvas(res)

    # --- Filters (with performance timing) ---
    def _apply_smooth(self):
        arr = self._get_img_array()
        if arr is None:
            return

        print("Applying Smoothing Filter...")
        t_start = time.perf_counter()

        # Smoothing (Mean) Filter
        kernel = np.ones((3, 3)) / 9.0
        res = ip.convolve(arr, kernel)

        t_end = time.perf_counter()
        print(f"Finished in {t_end - t_start:.4f} seconds.")

        self._update_canvas(res)

    def _apply_median(self):
        arr = self._get_img_array()
        if arr is None:
            return

        print("Applying Median Filter...")
        t_start = time.perf_counter()

        # Median Filter
        res = ip.median_filter(arr, 3)

        t_end = time.perf_counter()
        print(f"Finished in {t_end - t_start:.4f} seconds.")

        self._update_canvas(res)

    def _apply_sobel(self):
        arr = self._get_img_array()
        if arr is None:
            return

        print("Applying Sobel Edge Detection...")
        t_start = time.perf_counter()

        # Sobel Operator
        res = ip.sobel_filter(arr)

        t_end = time.perf_counter()
        print(f"Finished in {t_end - t_start:.4f} seconds.")

        self._update_canvas(res)

    def _apply_highpass(self):
        arr = self._get_img_array()
        if arr is None:
            return

        print("Applying High-Pass Filter...")
        t_start = time.perf_counter()

        # High-Pass (Laplacian-like)
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
        res = ip.convolve(arr, kernel)

        t_end = time.perf_counter()
        print(f"Finished in {t_end - t_start:.4f} seconds.")

        self._update_canvas(res)

    def _apply_gauss(self):
        arr = self._get_img_array()
        if arr is None:
            return

        print("Applying Gaussian Blur...")
        t_start = time.perf_counter()

        # Gaussian Blur approximation (3x3)
        kernel = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]]) / 16.0
        res = ip.convolve(arr, kernel)

        t_end = time.perf_counter()
        print(f"Finished in {t_end - t_start:.4f} seconds.")

        self._update_canvas(res)

    def _apply_custom(self):
        arr = self._get_img_array()
        if arr is None:
            return

        try:
            txt = self.kernel_input.text()
            vals = [float(x) for x in txt.split(",")]
            if len(vals) != 9:
                print("Custom kernel must have 9 values for 3x3")
                return

            print("Applying Custom Kernel...")
            t_start = time.perf_counter()

            # Custom Kernel Application
            kernel = np.array(vals).reshape(3, 3)
            res = ip.convolve(arr, kernel)

            t_end = time.perf_counter()
            print(f"Finished in {t_end - t_start:.4f} seconds.")

            self._update_canvas(res)
        except ValueError:
            print("Invalid kernel format")
