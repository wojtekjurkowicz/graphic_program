from PySide6.QtCore import QPoint

from core.primitives import Bezier, Circle, Line, Rect


def test_line_initialization():
    p0 = QPoint(0, 0)
    p1 = QPoint(100, 100)
    line = Line(p0, p1)
    assert line.p0 == p0
    assert line.p1 == p1


def test_line_hit_test():
    line = Line(QPoint(0, 0), QPoint(100, 100))

    assert line.hit_test_body(QPoint(50, 50), tol=2) is True

    assert line.hit_test_body(QPoint(51, 50), tol=5) is True

    assert line.hit_test_body(QPoint(0, 100), tol=5) is False


def test_line_move_handle():
    line = Line(QPoint(0, 0), QPoint(100, 100))

    line.move_handle(0, QPoint(10, 10))

    assert line.p0 == QPoint(10, 10)
    assert line.p1 == QPoint(100, 100)


def test_rect_hit_test_edge():
    rect = Rect(QPoint(0, 0), QPoint(50, 50))

    assert rect.hit_test_body(QPoint(0, 25), tol=2) is True
    assert rect.hit_test_body(QPoint(25, 50), tol=2) is True

    assert rect.hit_test_body(QPoint(25, 25), tol=2) is False


def test_circle_radius():
    circle = Circle(QPoint(0, 0), QPoint(3, 4))
    assert circle._radius() == 5


def test_circle_hit_test():
    circle = Circle(QPoint(0, 0), QPoint(10, 0))  # Promień 10

    assert circle.hit_test_body(QPoint(0, 10), tol=2) is True

    assert circle.hit_test_body(QPoint(0, 0), tol=2) is False


def test_bezier_initialization():
    points = [QPoint(0, 0), QPoint(50, 100), QPoint(100, 0)]
    bezier = Bezier(points)

    assert len(bezier.points) == 3
    assert bezier.points[0] == QPoint(0, 0)
    assert bezier.points[1] == QPoint(50, 100)
    assert bezier.points[2] == QPoint(100, 0)


def test_bezier_move_handle():
    points = [QPoint(0, 0), QPoint(50, 100), QPoint(100, 0)]
    bezier = Bezier(points)

    new_pos = QPoint(50, 50)
    bezier.move_handle(1, new_pos)

    assert bezier.points[1] == new_pos
    assert bezier.points[0] == QPoint(0, 0)
    assert bezier.points[2] == QPoint(100, 0)


def test_bezier_translate():
    points = [QPoint(0, 0), QPoint(10, 10)]
    bezier = Bezier(points)

    bezier.translate(20, 30)

    assert bezier.points[0] == QPoint(20, 30)
    assert bezier.points[1] == QPoint(30, 40)


def test_bezier_hit_test_body():
    points = [QPoint(0, 0), QPoint(100, 0), QPoint(200, 0)]
    bezier = Bezier(points)

    assert bezier.hit_test_body(QPoint(50, 0), tol=2) is True

    assert bezier.hit_test_body(QPoint(50, 2), tol=2) is True

    assert bezier.hit_test_body(QPoint(50, 50), tol=2) is False
