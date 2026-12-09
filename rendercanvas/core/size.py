from typing import TypedDict


class SizeInfoDictType(TypedDict):
    native_physical_size: tuple[int, int]
    native_pixel_ratio: float
    resolution_scale: float
    zoom: float
    physical_size: tuple[int, int]
    pixel_ratio: float
    logical_size: tuple[float, float]
    # changed: bool  # is internal API, not public


class SizeInfo(dict):
    """A dict with size information, for internal use.

    Handy to have a separate dict, so that it can be passed to objects that need it.
    Also allows canvases to create size callbacks without holding a ref to the canvas.
    """

    def __init__(self):
        super().__init__()
        # Input
        self["native_physical_size"] = 1, 1
        self["native_pixel_ratio"] = 1.0
        # Modifiers
        self["resolution_scale"] = 1.0  # changes physical size and ratio
        self["zoom"] = 1.0  # changes logical size
        # Final
        self["physical_size"] = 1, 1
        self["pixel_ratio"] = 1.0
        self["logical_size"] = 1.0, 1.0
        self["changed"] = False

    def set_physical_size(self, width: int, height: int, pixel_ratio: float):
        """Must be called by subclasses when their size changes.

        The given pixel-ratio represents the 'native' pixel ratio. The canvas'
        zoom factor is multiplied with it to obtain the final pixel-ratio for
        this canvas.
        """
        self["native_physical_size"] = int(width), int(height)
        self["native_pixel_ratio"] = float(pixel_ratio)
        self._resolve()

    def _resolve(self):
        # Input
        physical_size = self["native_physical_size"]
        pixel_ratio = self["native_pixel_ratio"]

        # Apply resolution scale
        res_scale = self["resolution_scale"]
        physical_size = (
            int(physical_size[0] * res_scale),
            int(physical_size[1] * res_scale),
        )
        pixel_ratio = pixel_ratio * res_scale

        # Apply zoom
        zoom = self["zoom"]
        pixel_ratio = pixel_ratio * zoom

        # Determine logical size
        logical_size = (
            physical_size[0] / pixel_ratio,
            physical_size[1] / pixel_ratio,
        )

        # Store
        self["physical_size"] = physical_size
        self["pixel_ratio"] = pixel_ratio
        self["logical_size"] = logical_size

        # We mark as changed unconditionally; it's up to the backend to avoid unnecessary calls.
        self["changed"] = True

    def set_resolution_scale(self, scale: float) -> float:
        """Set the resolution scale, so the produced bitmap has a lower than native resolution.

        The given value is clipped to ``[0.1, 1.0]``.

        Can only be used with bitmap-present; screen present will fail with mismatched texture sizes.

        Intended to improve performance for remote backends.
        This is very similar to the resolution-scale feature in games that trades image quality
        for performance. The most common application would be to use a scale of 0.5 on HiDPI
        displays to mimic a normal display.


        Technically, with a scale smaller than one, both the `physical_size` and `pixel_ratio` are reduced.

        This method is not readly accessible via ``canvas.set_zoom()``, since it is bitmap only.
        Canvas backends that only present via bitmaps can expose it publicly.
        """
        scale = max(0.1, min(1.0, float(scale)))
        self["resolution_scale"] = scale
        self._resolve()
        return scale

    def set_zoom(self, zoom: float) -> float:
        """Set the zoom factor, so that everything is rendered at a different scale.

        Sensible values are typically between 0.2 and 5.0 (i.e. 20% - 500%).
        The given value is clipped to ``[0.001, 1000.0]``.

        Intended to scale all content that is expressed in logical pixels.
        This is very similar to the zoom utility in browsers.

        Technically, with a zoom factor larger than 1, the `pixel_ratio` is increased,
        and the `logical_size` decreased.

        This method is accessible via ``canvas.set_zoom()``.
        """
        # Firefox clips to 20%-500%, Chrome to 25%-500%
        # But who knows what crazy use-case our users come up with, so allow a factor thousand.
        zoom = max(0.001, min(1000.0, float(zoom)))
        self["zoom"] = zoom
        self._resolve()
        return zoom
