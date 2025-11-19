"""
High-performance image processing algorithms using Numba JIT compilation.

This module implements fundamental raster operations including:
- Point-wise arithmetic and brightness adjustments.
- Grayscale conversion (Average and Luminance).
- Spatial filtering (Convolution, Median, Sobel).

All functions are decorated with @jit(nopython=True) to ensure they run
at C-like speeds by avoiding the Python interpreter overhead in loops.
"""

import numpy as np
from numba import jit


@jit(nopython=True)
def apply_point_operation(img_array, value, op_type):
    """
    Performs point-wise arithmetic operations on pixel channels.

    Operations supported via `op_type`:
    0: Addition (Image + value)
    1: Subtraction (Image - value)
    2: Multiplication (Image * value)
    3: Division (Image / value)
    4: Brightness adjustment (Same as addition)

    Args:
        img_array (np.ndarray): Input image buffer.
        value (float): The scalar value to apply.
        op_type (int): The operation code.

    Returns:
        np.ndarray: The processed image with values clipped to [0, 255].
    """
    height, width, channels = img_array.shape
    out = np.zeros_like(img_array)

    for y in range(height):
        for x in range(width):
            for c in range(channels):
                px = img_array[y, x, c]
                res = 0.0

                if op_type == 0:
                    res = px + value
                elif op_type == 1:
                    res = px - value
                elif op_type == 2:
                    res = px * value
                elif op_type == 3:
                    if value != 0:
                        res = px / value
                elif op_type == 4:
                    res = px + value

                if res > 255:
                    res = 255
                if res < 0:
                    res = 0

                out[y, x, c] = int(res)

    return out


@jit(nopython=True)
def to_grayscale_avg(img_array):
    """
    Converts an RGB image to grayscale using the arithmetic mean method.
    Formula: Gray = (R + G + B) / 3
    """
    height, width, channels = img_array.shape
    out = np.zeros_like(img_array)

    for y in range(height):
        for x in range(width):
            r = img_array[y, x, 0]
            g = img_array[y, x, 1]
            b = img_array[y, x, 2]

            # Integer division for speed
            gray = int((r + g + b) / 3)

            out[y, x, 0] = gray
            out[y, x, 1] = gray
            out[y, x, 2] = gray
    return out


@jit(nopython=True)
def to_grayscale_luma(img_array):
    """
    Converts an RGB image to grayscale using the weighted luminance method.
    Formula: Gray = 0.299*R + 0.587*G + 0.114*B
    This matches human brightness perception better than the average method.
    """
    height, width, channels = img_array.shape
    out = np.zeros_like(img_array)

    for y in range(height):
        for x in range(width):
            r = img_array[y, x, 0]
            g = img_array[y, x, 1]
            b = img_array[y, x, 2]

            gray = int(0.299 * r + 0.587 * g + 0.114 * b)
            out[y, x, 0] = gray
            out[y, x, 1] = gray
            out[y, x, 2] = gray
    return out


@jit(nopython=True)
def convolve(img_array, kernel):
    """
    Applies a generic 2D convolution with an arbitrary kernel size.

    Used for:
    - Smoothing (Box blur)
    - Edge detection (High-pass filters)
    - Gaussian blur

    The function automatically handles padding based on kernel dimensions.
    """
    height, width, channels = img_array.shape
    k_h, k_w = kernel.shape
    pad_h = k_h // 2
    pad_w = k_w // 2

    out = np.zeros_like(img_array)

    # Iterate over the image (excluding borders based on padding)
    for y in range(pad_h, height - pad_h):
        for x in range(pad_w, width - pad_w):
            for c in range(channels):
                acc = 0.0
                # Apply the kernel
                for ky in range(k_h):
                    for kx in range(k_w):
                        img_val = img_array[y + ky - pad_h, x + kx - pad_w, c]
                        acc += img_val * kernel[ky, kx]

                if acc > 255:
                    acc = 255
                if acc < 0:
                    acc = 0
                out[y, x, c] = int(acc)

    return out


@jit(nopython=True)
def median_filter(img_array, size=3):
    """
    Applies a non-linear Median Filter to reduce noise (salt-and-pepper).

    It works by collecting all pixels in the window, sorting them,
    and selecting the middle value.
    """
    height, width, channels = img_array.shape
    pad = size // 2
    out = np.zeros_like(img_array)
    window_size = size * size

    for y in range(pad, height - pad):
        for x in range(pad, width - pad):
            for c in range(channels):
                # Create a temporary buffer for the window
                window_arr = np.zeros(window_size, dtype=np.uint8)
                idx = 0

                # Collect neighbors
                for ky in range(-pad, pad + 1):
                    for kx in range(-pad, pad + 1):
                        window_arr[idx] = img_array[y + ky, x + kx, c]
                        idx += 1

                # Sort to find the median
                window_arr.sort()

                median_val = window_arr[window_size // 2]
                out[y, x, c] = median_val

    return out


@jit(nopython=True)
def sobel_filter(img_array):
    """
    Performs Edge Detection using the Sobel operator.

    Calculates the gradient magnitude using two 3x3 kernels:
    - Gx: Horizontal changes
    - Gy: Vertical changes

    Final pixel value = sqrt(Gx^2 + Gy^2).
    """
    height, width, channels = img_array.shape
    out = np.zeros_like(img_array)

    Gx = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]])
    Gy = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]])

    for y in range(1, height - 1):
        for x in range(1, width - 1):
            for c in range(channels):
                val_x = 0.0
                val_y = 0.0

                for ky in range(3):
                    for kx in range(3):
                        px = img_array[y + ky - 1, x + kx - 1, c]
                        val_x += px * Gx[ky, kx]
                        val_y += px * Gy[ky, kx]

                val = np.sqrt(val_x**2 + val_y**2)

                if val > 255:
                    val = 255
                if val < 0:
                    val = 0
                out[y, x, c] = int(val)

    return out
