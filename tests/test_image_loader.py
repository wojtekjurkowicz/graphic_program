import pytest
from PySide6.QtGui import QImage

from core.image_loader import ImageLoaderError, load_image


def create_ppm_p3(path, w, h, max_val, data_str):
    content = f"P3\n# Comment test\n{w} {h}\n{max_val}\n{data_str}\n"
    with open(path, "w") as f:
        f.write(content)


def create_ppm_p6(path, w, h, max_val, data_bytes):
    header = f"P6\n{w} {h}\n{max_val}\n".encode("latin-1")
    with open(path, "wb") as f:
        f.write(header + data_bytes)


def test_load_ppm_p3_simple(tmp_path):
    p = tmp_path / "test_p3.ppm"
    create_ppm_p3(p, 2, 1, 255, "255 0 0  0 255 0")

    img = load_image(str(p))

    assert isinstance(img, QImage)
    assert img.width() == 2
    assert img.height() == 1

    c1 = img.pixelColor(0, 0)
    assert c1.red() == 255 and c1.green() == 0

    c2 = img.pixelColor(1, 0)
    assert c2.green() == 255


def test_load_ppm_p6_binary(tmp_path):
    p = tmp_path / "test_p6.ppm"
    data = b"\xFF\x00\x00\x00\xFF\x00"
    create_ppm_p6(p, 2, 1, 255, data)

    img = load_image(str(p))

    assert img.width() == 2
    assert img.pixelColor(0, 0).red() == 255


def test_load_ppm_maxval_scaling(tmp_path):
    p = tmp_path / "test_scale.ppm"
    create_ppm_p3(p, 1, 1, 100, "100 100 100")

    img = load_image(str(p))
    c = img.pixelColor(0, 0)

    assert 253 <= c.red() <= 255


def test_load_invalid_magic(tmp_path):
    p = tmp_path / "bad.ppm"
    with open(p, "w") as f:
        f.write("P9\n10 10\n255\n")

    with pytest.raises(ImageLoaderError) as excinfo:
        load_image(str(p))
    assert "bad magic number" in str(excinfo.value)


def test_load_truncated_file(tmp_path):
    p = tmp_path / "truncated.ppm"
    create_ppm_p3(p, 2, 2, 255, "255 255 255")

    with pytest.raises(ImageLoaderError) as excinfo:
        load_image(str(p))
    assert "Not enough data" in str(excinfo.value)
