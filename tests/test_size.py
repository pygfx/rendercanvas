"""
Test size mechanics.
"""

from testutils import run_tests
from rendercanvas.core.size import SizeInfo
from rendercanvas.base import BaseRenderCanvas


def test_size_info_basic():
    si = SizeInfo()
    assert si["physical_size"] == (1, 1)
    assert si["logical_size"] == (1.0, 1.0)
    assert si["pixel_ratio"] == 1.0
    assert si["changed"] is False

    # Backends setting physical size
    si.set_physical_size(10, 10, 1)

    assert si["physical_size"] == (10, 10)
    assert si["logical_size"] == (10.0, 10.0)
    assert si["pixel_ratio"] == 1.0
    assert si["changed"] is True

    # Different pixel ratio
    si.set_physical_size(10, 10, 2.5)

    assert si["physical_size"] == (10, 10)
    assert si["logical_size"] == (4.0, 4.0)
    assert si["pixel_ratio"] == 2.5
    assert si["changed"] is True


def test_size_info_resolution_scale():
    si = SizeInfo()
    si.set_physical_size(1200, 1200, 2.0)

    assert si["physical_size"] == (1200, 1200)
    assert si["logical_size"] == (600.0, 600.0)
    assert si["pixel_ratio"] == 2.0

    # Adjust scale
    si.set_resolution_scale(0.5)

    assert si["physical_size"] == (600, 600)
    assert si["logical_size"] == (600.0, 600.0)
    assert si["native_pixel_ratio"] == 2.0
    assert si["pixel_ratio"] == 1.0

    # Backend updates its size, scale is maintained
    si.set_physical_size(1800, 1800, 2.0)

    assert si["physical_size"] == (900, 900)
    assert si["logical_size"] == (900.0, 900.0)
    assert si["native_pixel_ratio"] == 2.0
    assert si["pixel_ratio"] == 1.0

    # Backend updates its physical size
    si.set_physical_size(600, 600, 1.0)

    assert si["physical_size"] == (300, 300)
    assert si["logical_size"] == (600.0, 600.0)
    assert si["native_pixel_ratio"] == 1.0
    assert si["pixel_ratio"] == 0.5

    # Adjust scale last time
    si.set_resolution_scale(1 / 3)

    assert si["physical_size"] == (200, 200)
    assert si["logical_size"] == (600.0, 600.0)
    assert si["native_pixel_ratio"] == 1.0
    assert si["pixel_ratio"] == 1 / 3


def test_size_info_zoom():
    si = SizeInfo()
    si.set_physical_size(1200, 1200, 2.0)

    assert si["physical_size"] == (1200, 1200)
    assert si["logical_size"] == (600.0, 600.0)
    assert si["pixel_ratio"] == 2.0

    # Adjust zoom
    si.set_zoom(3)

    assert si["physical_size"] == (1200, 1200)
    assert si["logical_size"] == (200.0, 200.0)
    assert si["native_pixel_ratio"] == 2.0
    assert si["pixel_ratio"] == 6.0

    # Backend updates its size, zoom is maintained
    si.set_physical_size(1800, 1800, 2.0)

    assert si["physical_size"] == (1800, 1800)
    assert si["logical_size"] == (300.0, 300.0)
    assert si["native_pixel_ratio"] == 2.0
    assert si["pixel_ratio"] == 6.0

    # Backend updates its physical size
    si.set_physical_size(600, 600, 1.0)

    assert si["physical_size"] == (600, 600)
    assert si["logical_size"] == (200.0, 200.0)
    assert si["native_pixel_ratio"] == 1.0
    assert si["pixel_ratio"] == 3.0

    # Adjust zoom last time
    si.set_zoom(2)

    assert si["physical_size"] == (600, 600)
    assert si["logical_size"] == (300.0, 300.0)
    assert si["native_pixel_ratio"] == 1.0
    assert si["pixel_ratio"] == 2.0


def test_size_info_clipping():
    si = SizeInfo()
    si.set_physical_size(1000, 500, 2.0)
    assert si["pixel_ratio"] == 2.0

    # Zoom is clipped to [0.001, 1000.0]; the clipped value is stored and returned
    assert si.set_zoom(0.001) == 0.001
    assert si["zoom"] == 0.001
    assert si["pixel_ratio"] == 0.002

    assert si.set_zoom(1000.0) == 1000.0
    assert si["zoom"] == 1000.0
    assert si["pixel_ratio"] == 2000.0
    assert si["logical_size"] == (0.5, 0.25)

    # Values in the sensible range (0.2 - 5.0) pass through
    assert si.set_zoom(0.2) == 0.2
    assert si.set_zoom(5.0) == 5.0
    assert si["zoom"] == 5.0

    assert si.set_zoom(0) == 0.001
    assert si.set_zoom(-100) == 0.001
    assert si.set_zoom(0.0009) == 0.001
    assert si["zoom"] == 0.001

    assert si.set_zoom(1001) == 1000.0
    assert si.set_zoom(1e9) == 1000.0
    assert si["zoom"] == 1000.0

    # Resolution scale is clipped to [0.1, 1.0]; the clipped value is stored and returned
    si.set_zoom(1.0)
    assert si.set_resolution_scale(0.1) == 0.1
    assert si["resolution_scale"] == 0.1
    assert si["physical_size"] == (100, 50)
    assert si["pixel_ratio"] == 0.2

    assert si.set_resolution_scale(1.0) == 1.0
    assert si["physical_size"] == (1000, 500)
    assert si["pixel_ratio"] == 2.0

    assert si.set_resolution_scale(0) == 0.1
    assert si.set_resolution_scale(-3) == 0.1
    assert si.set_resolution_scale(0.099) == 0.1
    assert si["resolution_scale"] == 0.1

    assert si.set_resolution_scale(2) == 1.0
    assert si.set_resolution_scale(1.5) == 1.0
    assert si["resolution_scale"] == 1.0


class MyRenderCanvas(BaseRenderCanvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._requested_size = None
        self._final_canvas_init()

    def _rc_set_logical_size(self, w, h):
        self._requested_size = w, h

    def apply_size(self):
        if self._requested_size:
            self._size_info.set_physical_size(*self._requested_size, 1)
            self._requested_size = None


def test_canvas_sizing():
    c = MyRenderCanvas(size=None)

    assert c.get_logical_size() == (1.0, 1.0)

    c = MyRenderCanvas()

    assert c.get_logical_size() == (1.0, 1.0)
    assert c.get_physical_size() == (1, 1)
    assert c.get_pixel_ratio() == 1

    c.apply_size()

    assert c.get_logical_size() == (640.0, 480.0)
    assert c.get_physical_size() == (640, 480)
    assert c.get_pixel_ratio() == 1.0


if __name__ == "__main__":
    run_tests(globals())
