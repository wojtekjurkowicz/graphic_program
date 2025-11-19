import numpy as np
import pytest

import core.histogram_algo as ha
import core.image_processing as ip


@pytest.fixture
def sample_image():
    img = np.array(
        [[[10, 20, 30], [100, 100, 100]], [[200, 200, 200], [250, 250, 250]]], dtype=np.uint8
    )
    return img


def test_point_operation_add(sample_image):
    res = ip.apply_point_operation(sample_image, 10, 0)

    assert res[0, 0, 0] == 20

    assert res[1, 1, 0] == 255


def test_point_operation_subtract(sample_image):
    res = ip.apply_point_operation(sample_image, 20, 1)

    assert res[0, 0, 0] == 0


def test_grayscale_avg(sample_image):
    res = ip.to_grayscale_avg(sample_image)

    assert res[0, 0, 0] == 20
    assert res[0, 0, 1] == 20
    assert res[0, 0, 2] == 20


def test_grayscale_luma(sample_image):
    res = ip.to_grayscale_luma(sample_image)
    assert res[0, 1, 0] == 100


def test_calculate_histogram():
    img = np.array([[0, 50], [50, 255]], dtype=np.uint8)
    hist = ha.calculate_histogram(img)

    assert len(hist) == 256
    assert hist[0] == 1
    assert hist[50] == 2
    assert hist[255] == 1
    assert hist[100] == 0


def test_thresholding():
    img = np.array([[10, 200], [50, 150]], dtype=np.uint8)

    img_rgb = np.stack((img,) * 3, axis=-1)

    res = ha.apply_threshold(img_rgb, 100)

    assert res[0, 0, 0] == 0
    assert res[0, 1, 0] == 255
