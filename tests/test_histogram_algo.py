import numpy as np
import pytest

import core.histogram_algo as ha


@pytest.fixture
def gray_image():
    return np.array(
        [[0, 0, 100, 100], [0, 0, 100, 100], [200, 200, 255, 255], [200, 200, 255, 255]],
        dtype=np.uint8,
    )


def test_calculate_histogram(gray_image):
    hist = ha.calculate_histogram(gray_image)
    assert len(hist) == 256
    assert hist[0] == 4
    assert hist[100] == 4
    assert hist[200] == 4
    assert hist[255] == 4
    assert hist[50] == 0


def test_histogram_stretching():
    low_contrast = np.array([[100, 150], [100, 150]], dtype=np.uint8)

    res = ha.histogram_stretching(low_contrast)

    assert np.min(res) == 0
    assert np.max(res) == 255


def test_histogram_equalization():
    img = np.array([[0, 50], [100, 150]], dtype=np.uint8)
    res = ha.histogram_equalization(img)

    assert res.dtype == np.uint8
    assert np.min(res) >= 0
    assert np.max(res) <= 255
    assert res[1, 1] == 255


def test_iterative_threshold():
    hist = np.zeros(256, dtype=np.int32)
    hist[10] = 50
    hist[200] = 50

    threshold = ha.get_mean_iterative_threshold(hist)

    assert 100 < threshold < 110


def test_threshold_percent_black():
    img = np.zeros((10, 10), dtype=np.uint8)
    img[:, :] = 255
    img[0, :] = 0

    t = ha.threshold_percent_black(img, 0.05)

    assert t == 0
