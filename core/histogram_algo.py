"""
Module for Histogram Analysis, Equalization, and Image Binarization.

This module implements core algorithms for image enhancement and segmentation
based on histogram manipulation. It leverages NumPy for vectorized operations
and Numba for JIT compilation of iterative algorithms, ensuring high performance
for pixel-level processing.

Key Functionalities:
- Histogram Calculation: Efficient computation of image histograms.
- Contrast Enhancement:
    - Histogram Stretching: Normalizes intensity values to the full 0-255 range.
    - Histogram Equalization: Flattens the histogram to uniformly distribute intensities.
- Binarization (Thresholding):
    - Manual Thresholding: User-defined threshold value.
    - Automated Thresholding:
        - Percent Black Selection: Threshold based on a target percentage of black pixels.
        - Mean Iterative Selection (ISODATA): Iteratively refines the threshold based on
          the means of foreground and background intensities.

Performance Optimization:
- Uses NumPy's `bincount` for O(n) histogram calculation (faster than `np.histogram`).
- Uses vectorized NumPy operations for stretching and equalization where possible.
- Uses `@jit` (Numba) for the iterative ISODATA algorithm to achieve C-like speeds.
"""

import numpy as np
from numba import jit

from .image_processing import to_grayscale_luma as to_grayscale


def calculate_histogram(img_array):
    """
    Calculates the histogram of a grayscale image array.

    Performance Optimization:
    Uses `np.bincount` on the flattened array, which is significantly faster
    than `np.histogram` for integer data.

    Args:
        img_array (np.ndarray): Input 2D grayscale image array.

    Returns:
        np.ndarray: 1D array of size 256 representing the histogram counts.
    """
    flat = img_array.ravel()
    return np.bincount(flat, minlength=256)


def histogram_stretching(img_array):
    """
    Performs Histogram Stretching (Normalization) on an image.

    This algorithm linearly scales the pixel intensity values so that the
    minimum intensity becomes 0 and the maximum becomes 255. This enhances
    contrast in images with a narrow histogram range.

    Handles both 2D (grayscale) and 3D (RGB) arrays. For RGB, it processes
    each channel independently.

    Args:
        img_array (np.ndarray): Input image array (H, W) or (H, W, 3).

    Returns:
        np.ndarray: Contrast-stretched image array of the same shape.
    """
    out = np.zeros_like(img_array)

    # Determine if the image is grayscale (2D) or color (3D)
    channels = 1 if len(img_array.shape) == 2 else img_array.shape[2]

    for c in range(channels):
        if channels > 1:
            band = img_array[:, :, c]
        else:
            band = img_array

        min_val = np.min(band)
        max_val = np.max(band)

        if max_val - min_val == 0:
            # Cannot stretch a flat histogram (single color image)
            res = band
        else:
            # Linear scaling formula: (x - min) * (255 / (max - min))
            # Cast to float32 for precision during calculation.
            res = (band.astype(np.float32) - min_val) * (255.0 / (max_val - min_val))

        # Clip values to [0, 255] and round to nearest integer
        res = np.clip(res, 0, 255)
        res = (res + 0.5).astype(np.uint8)

        if channels > 1:
            out[:, :, c] = res
        else:
            out = res

    return out


def histogram_equalization(img_array):
    """
    Performs Histogram Equalization on an image.

    This technique increases global contrast by transforming pixel intensities
    so that the output histogram is approximately uniform (flat). It works by
    mapping the Cumulative Distribution Function (CDF) of the original image
    to a linear range.

    Handles both 2D (grayscale) and 3D (RGB) arrays channel-by-channel.

    Args:
        img_array (np.ndarray): Input image array (H, W) or (H, W, 3).

    Returns:
        np.ndarray: Equalized image array of the same shape.
    """
    out = np.zeros_like(img_array)
    channels = 1 if len(img_array.shape) == 2 else img_array.shape[2]

    for c in range(channels):
        if channels > 1:
            band = img_array[:, :, c]
        else:
            band = img_array

        # Calculate the histogram
        hist, bins = np.histogram(band.flatten(), 256, [0, 256])

        # Calculate the Cumulative Distribution Function (CDF)
        cdf = hist.cumsum()

        # Normalize the CDF
        # We mask 0 values (background) to avoid affecting the equalization range
        cdf_m = np.ma.masked_equal(cdf, 0)
        # Normalization formula: (cdf - min) * 255 / (max - min)
        cdf_m = (cdf_m - cdf_m.min()) * 255 / (cdf_m.max() - cdf_m.min())
        # Fill masked values back with 0
        cdf = np.ma.filled(cdf_m, 0).astype("uint8")

        # Use the CDF as a lookup table to map original pixels to new values
        res = cdf[band]

        if channels > 1:
            out[:, :, c] = res
        else:
            out = res

    return out


def _get_gray_2d(img_array):
    """
    Helper function to ensure a 2D grayscale representation of an image.

    If the input is RGB (3D), it converts it to grayscale using luminance
    and returns a 2D array. If it's already 2D, it returns it as is.
    This is crucial for thresholding algorithms which operate on intensity maps.

    Args:
        img_array (np.ndarray): Input image array.

    Returns:
        np.ndarray: 2D grayscale intensity map (H, W).
    """
    if len(img_array.shape) == 2:
        return img_array

    gray_3ch = to_grayscale(img_array)
    # to_grayscale returns (H, W, 3) where R=G=B. We only need one channel.
    if len(gray_3ch.shape) == 3:
        return gray_3ch[:, :, 0]
    return gray_3ch


def apply_threshold(img_array, threshold):
    """
    Applies binary thresholding to an image.

    Pixels greater than the threshold become white (255), and others become black (0).
    The result is returned as a 3-channel RGB image for compatibility with
    display widgets (QImage), where R=G=B=binary_value.

    Args:
        img_array (np.ndarray): Input image array.
        threshold (int): Threshold value (0-255).

    Returns:
        np.ndarray: Binarized RGB image array (H, W, 3).
    """
    gray_2d = _get_gray_2d(img_array)

    # Vectorized comparison: creates a boolean mask, then multiplies by 255
    binary = (gray_2d > threshold) * 255
    binary = binary.astype(np.uint8)

    # Reconstruct RGB image for display
    h, w = gray_2d.shape
    rgb_out = np.empty((h, w, 3), dtype=np.uint8)
    rgb_out[:, :, 0] = binary
    rgb_out[:, :, 1] = binary
    rgb_out[:, :, 2] = binary

    return rgb_out


def threshold_percent_black(img_array, percent):
    """
    Calculates a threshold based on the 'Percent Black Selection' method.

    This method finds a threshold T such that the percentage of pixels
    with intensity <= T is approximately equal to the given `percent`.
    It uses the Cumulative Distribution Function (CDF) of the histogram.

    Args:
        img_array (np.ndarray): Input image array.
        percent (float): Target percentage of black pixels (0.0 to 1.0).

    Returns:
        int: Calculated threshold value (0-255).
    """
    gray_2d = _get_gray_2d(img_array)
    hist = calculate_histogram(gray_2d)
    total_pixels = gray_2d.size

    cumsum = np.cumsum(hist)

    # Calculate the target number of pixels that should be black
    target_count = total_pixels * percent

    # Find the first index in the CDF that exceeds the target count
    threshold_idx = np.searchsorted(cumsum, target_count)

    return threshold_idx


@jit(nopython=True)
def get_mean_iterative_threshold(hist):
    """
    Calculates the optimal threshold using the Mean Iterative Selection (ISODATA) method.

    This iterative algorithm finds a threshold that equals the average of the
    means of the two resulting classes (background and foreground).

    Algorithm steps:
    1. Initialize threshold T (e.g., 128).
    2. Split histogram into two parts: <= T (background) and > T (foreground).
    3. Calculate the mean intensity (mu1, mu2) for each part.
    4. Update T = (mu1 + mu2) / 2.
    5. Repeat until T converges (change < 0.5).

    Performance:
    This function is JIT-compiled with Numba (`@jit`) because the iterative
    loop and array slicing are computationally intensive in pure Python.

    Args:
        hist (np.ndarray): Histogram of the image.

    Returns:
        int: Converged threshold value.
    """
    T = 128.0  # Initial guess
    T_old = 0.0

    indices = np.arange(256)

    # Iterate until convergence
    while abs(T - T_old) > 0.5:
        T_old = T

        t_int = int(T)

        # Slice histogram into background (h1) and foreground (h2)
        h1 = hist[: t_int + 1]
        i1 = indices[: t_int + 1]
        count1 = np.sum(h1)

        h2 = hist[t_int + 1 :]
        i2 = indices[t_int + 1 :]
        count2 = np.sum(h2)

        # Calculate weighted means for both classes
        if count1 == 0:
            mu1 = 0.0
        else:
            mu1 = np.sum(h1 * i1) / count1

        if count2 == 0:
            mu2 = 0.0
        else:
            mu2 = np.sum(h2 * i2) / count2

        # Update threshold to the average of the means
        T = (mu1 + mu2) / 2.0

    return int(T)


def threshold_mean_iterative(img_array):
    """
    Wrapper function for Mean Iterative Selection.

    Prepares the 2D grayscale histogram and calls the JIT-compiled solver.

    Args:
        img_array (np.ndarray): Input image array.

    Returns:
        int: Calculated optimal threshold.
    """
    gray_2d = _get_gray_2d(img_array)
    hist = calculate_histogram(gray_2d)
    return get_mean_iterative_threshold(hist)
