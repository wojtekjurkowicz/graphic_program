import numpy as np
from numba import jit

from .image_processing import to_grayscale_luma as to_grayscale


def calculate_histogram(img_array):
    flat = img_array.ravel()
    return np.bincount(flat, minlength=256)


def histogram_stretching(img_array):
    out = np.zeros_like(img_array)

    channels = 1 if len(img_array.shape) == 2 else img_array.shape[2]

    for c in range(channels):
        if channels > 1:
            band = img_array[:, :, c]
        else:
            band = img_array

        min_val = np.min(band)
        max_val = np.max(band)

        if max_val - min_val == 0:
            res = band
        else:
            res = (band.astype(np.float32) - min_val) * (255.0 / (max_val - min_val))

        res = np.clip(res, 0, 255)
        res = (res + 0.5).astype(np.uint8)

        if channels > 1:
            out[:, :, c] = res
        else:
            out = res

    return out


def histogram_equalization(img_array):
    out = np.zeros_like(img_array)
    channels = 1 if len(img_array.shape) == 2 else img_array.shape[2]

    for c in range(channels):
        if channels > 1:
            band = img_array[:, :, c]
        else:
            band = img_array

        hist, bins = np.histogram(band.flatten(), 256, [0, 256])

        cdf = hist.cumsum()

        cdf_m = np.ma.masked_equal(cdf, 0)
        cdf_m = (cdf_m - cdf_m.min()) * 255 / (cdf_m.max() - cdf_m.min())
        cdf = np.ma.filled(cdf_m, 0).astype("uint8")

        res = cdf[band]

        if channels > 1:
            out[:, :, c] = res
        else:
            out = res

    return out


def _get_gray_2d(img_array):
    if len(img_array.shape) == 2:
        return img_array

    gray_3ch = to_grayscale(img_array)
    if len(gray_3ch.shape) == 3:
        return gray_3ch[:, :, 0]
    return gray_3ch


def apply_threshold(img_array, threshold):
    gray_2d = _get_gray_2d(img_array)

    binary = (gray_2d > threshold) * 255
    binary = binary.astype(np.uint8)

    h, w = gray_2d.shape
    rgb_out = np.empty((h, w, 3), dtype=np.uint8)
    rgb_out[:, :, 0] = binary
    rgb_out[:, :, 1] = binary
    rgb_out[:, :, 2] = binary

    return rgb_out


def threshold_percent_black(img_array, percent):
    gray_2d = _get_gray_2d(img_array)
    hist = calculate_histogram(gray_2d)
    total_pixels = gray_2d.size

    cumsum = np.cumsum(hist)

    target_count = total_pixels * percent
    threshold_idx = np.searchsorted(cumsum, target_count)

    return threshold_idx


@jit(nopython=True)
def get_mean_iterative_threshold(hist):
    T = 128.0
    T_old = 0.0

    indices = np.arange(256)

    while abs(T - T_old) > 0.5:
        T_old = T

        t_int = int(T)

        h1 = hist[: t_int + 1]
        i1 = indices[: t_int + 1]
        count1 = np.sum(h1)

        h2 = hist[t_int + 1 :]
        i2 = indices[t_int + 1 :]
        count2 = np.sum(h2)

        if count1 == 0:
            mu1 = 0.0
        else:
            mu1 = np.sum(h1 * i1) / count1

        if count2 == 0:
            mu2 = 0.0
        else:
            mu2 = np.sum(h2 * i2) / count2

        T = (mu1 + mu2) / 2.0

    return int(T)


def threshold_mean_iterative(img_array):
    gray_2d = _get_gray_2d(img_array)
    hist = calculate_histogram(gray_2d)
    return get_mean_iterative_threshold(hist)
