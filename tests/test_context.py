import numpy as np
from rendercanvas.contexts import (
    BaseContext,
    BitmapContext,
    BitmapContextToBitmap,
    WgpuContext,
    BitmapContextToScreen,
    WgpuContextToBitmap,
)
from rendercanvas.core.encoders import CAN_JPEG
from rendercanvas.offscreen import OffscreenRenderCanvas as ManualOffscreenRenderCanvas

from testutils import can_use_wgpu_lib, run_tests
import pytest


def get_test_bitmap(width, height):
    colors = [
        (255, 0, 0, 255),
        (0, 255, 0, 255),
        (0, 0, 255, 255),
        (0, 0, 0, 255),
        (50, 50, 50, 255),
        (128, 128, 128, 255),
        (205, 205, 205, 255),
        (255, 255, 255, 255),
    ]
    w = width // len(colors)
    bitmap = np.zeros((height, width, 4), np.uint8)
    for i, color in enumerate(colors):
        bitmap[:, i * w : (i + 1) * w, :] = color
    return bitmap


class CanvasWithExplicitPresentInfo(ManualOffscreenRenderCanvas):
    def __init__(self, present_info):
        super().__init__()
        self._present_info = present_info

    def _rc_get_present_info(self, present_methods):
        return self._present_info


class WgpuContextToBitmapLookLikeWgpuPy(WgpuContextToBitmap):
    """A WgpuContextToBitmap with an API like (the new) wgpu.GPUCanvasContext.

    The API's look close enough that we can mimic it with this. This allows
    testing a workflow that goes from bitmap -> wgpu -> wgpu -> bitmap
    """

    def set_physical_size(self, w, h):
        size_info = {
            "physical_size": (w, h),
            "native_pixel_ratio": 1.0,
            "total_pixel_ratio": 1.0,
            "logical_size": (float(w), float(h)),
        }
        self._rc_set_size_dict(size_info)

    def present(self):
        return self._rc_present(force_sync=True)

    def close(self):
        self._rc_close()


class BitmapContextToWgpuAndBackToBitmap(BitmapContextToScreen):
    """A bitmap context that takes a detour via wgpu :)"""

    present_methods = ["bitmap"]

    def _create_wgpu_py_context(self):
        self._wgpu_context = WgpuContextToBitmapLookLikeWgpuPy(self._present_info)


# %%


def test_context_size():
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("bitmap")

    # Size should be immediate
    assert canvas.get_physical_size() == (640, 480)
    assert context.physical_size == (640, 480)


def test_context_selection_bitmap():
    # Select our builtin bitmap context

    canvas = ManualOffscreenRenderCanvas()

    context = canvas.get_context("bitmap")
    assert isinstance(context, BitmapContext)
    assert isinstance(context, BaseContext)

    # Cannot select another context now
    with pytest.raises(RuntimeError):
        canvas.get_context("wgpu")

    # But can select the same one
    context2 = canvas.get_context("bitmap")
    assert context2 is context

    # And this also works
    context2 = canvas.get_bitmap_context()
    assert context2 is context


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_context_selection_wgpu():
    # Select our builtin bitmap context

    canvas = ManualOffscreenRenderCanvas()

    context = canvas.get_context("wgpu")
    assert isinstance(context, WgpuContext)
    assert isinstance(context, BaseContext)

    # Cannot select another context now
    with pytest.raises(RuntimeError):
        canvas.get_context("bitmap")

    # But can select the same one
    context2 = canvas.get_context("wgpu")
    assert context2 is context

    # And this also works
    context2 = canvas.get_wgpu_context()
    assert context2 is context


def test_context_selection_by_class():
    canvas = ManualOffscreenRenderCanvas()

    # Select by class
    context = canvas.get_context(BitmapContext)
    assert isinstance(context, BitmapContext)
    assert isinstance(context, BaseContext)

    # Again
    context2 = canvas.get_context(BitmapContext)
    assert context2 is context

    # Compatible with builtin bitmap
    context2 = canvas.get_context("bitmap")
    assert context2 is context

    # Cannot select another context now
    with pytest.raises(RuntimeError):
        canvas.get_context("wgpu")
    with pytest.raises(RuntimeError):
        canvas.get_context(WgpuContext)


def test_context_selection_by_custom_class():
    class MyContext1(BaseContext):
        present_methods = ["bitmap"]

    class MyContext2(BaseContext):
        present_methods = ["screen"]

    canvas = ManualOffscreenRenderCanvas()

    context = canvas.get_context(MyContext1)
    assert isinstance(context, MyContext1)
    assert context._present_info["method"] == "bitmap"

    canvas = ManualOffscreenRenderCanvas()

    with pytest.raises(TypeError) as err:
        canvas.get_context(MyContext2)
    assert "is not supported" in str(err)


def test_context_selection_fails():
    canvas = ManualOffscreenRenderCanvas()

    # Must provide a context type arg
    with pytest.raises(TypeError) as err:
        canvas.get_context()
    assert "context_type" in str(err)

    # Must be a string
    with pytest.raises(TypeError) as err:
        canvas.get_context([1, 2, 3])
    assert "must be 'bitmap', 'wgpu', or " in str(err)

    # Must be a valid string
    with pytest.raises(TypeError) as err:
        canvas.get_context("notacontexttype")
    assert "context type is invalid" in str(err)


def test_context_canvas_decides():
    # Method bitmap
    canvas = CanvasWithExplicitPresentInfo({"method": "bitmap"})
    c = canvas.get_context("bitmap")
    assert c.__class__.__name__.endswith("Bitmap")

    # Method screen (cannot do with this canvas)
    # canvas = CanvasWithExplicitPresentInfo({"method": "screen"})
    # c = canvas.get_context("bitmap")
    # assert c.__class__.__name__.endswith("Screen")

    # Nonexisting method
    canvas = CanvasWithExplicitPresentInfo({"method": "foobar"})
    with pytest.raises(RuntimeError) as err:
        c = canvas.get_context("bitmap")
    assert "is not part of the available methods" in str(err)

    # No method
    canvas = CanvasWithExplicitPresentInfo({})
    with pytest.raises(RuntimeError) as err:
        c = canvas.get_context("bitmap")
    assert "is not part of the available methods" in str(err)
    assert "None" in str(err)


def test_bitmap_context():
    # Create canvas, and select the rendering context
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("bitmap")
    assert isinstance(context, BitmapContext)

    # Create and set bitmap
    bitmap = get_test_bitmap(*canvas.get_physical_size())
    context.set_bitmap(bitmap)

    # Draw! This is not *that* interesting, it just passes the bitmap around
    result = canvas.draw()

    assert isinstance(result, np.ndarray)
    assert np.all(result == bitmap)

    # pssst ... it's actually the same data!
    bitmap.fill(42)
    assert np.all(result == bitmap)

    # Now we change the size

    bitmap = get_test_bitmap(50, 50)
    context.set_bitmap(bitmap)

    result = np.asarray(canvas.draw())

    assert result.shape == bitmap.shape
    assert np.all(result == bitmap)


def test_encoding_params_shared_dict():
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("bitmap")

    # The params are the "encoding" field of the present info, kept by reference.
    # There is no setter method; the dict is updated directly.
    assert context._encoding_params is context._present_info["encoding"]

    context._encoding_params.update(codec="png")
    context._encoding_params.update(quality=90)  # partial update keeps other fields
    assert context._encoding_params == {"codec": "png", "quality": 90}
    context._encoding_params["codec"] = "jpeg"
    assert context._encoding_params == {"codec": "jpeg", "quality": 90}


def test_encoding_params_updated_via_present_info_reference():
    # The canvas keeps the present info dict; updating its "encoding" field after
    # context creation must be picked up by the context (kept by reference).
    present_info = {
        "method": "bitmap",
        "formats": ["rgba-u8"],
        "encoding": {"codec": "array"},
    }
    canvas = CanvasWithExplicitPresentInfo(present_info)
    context = canvas.get_context("bitmap")
    context.set_bitmap(get_test_bitmap(16, 16))

    result = context._rc_present(force_sync=True)
    assert result["encoding"] == "array"
    assert isinstance(result["data"], np.ndarray)

    # The canvas updates the params dict directly, after the fact
    present_info["encoding"]["codec"] = "png"
    result = context._rc_present(force_sync=True)
    assert result["encoding"] == "png"
    assert isinstance(result["data"], bytes)
    assert result["data"].startswith(b"\x89PNG")


def test_bitmap_context_present_encoding():
    canvas = CanvasWithExplicitPresentInfo({"method": "bitmap", "formats": ["rgba-u8"]})
    context = canvas.get_context("bitmap")
    assert isinstance(context, BitmapContextToBitmap)

    bitmap = get_test_bitmap(64, 48)
    context.set_bitmap(bitmap)

    # Raw bitmap by default
    result = context._rc_present(force_sync=True)
    assert result["method"] == "bitmap"
    assert result["encoding"] == "array"
    assert result["format"] == "rgba-u8"
    assert isinstance(result["data"], np.ndarray)
    assert np.all(result["data"] == bitmap)

    # Request png at runtime; the next present is encoded
    context._encoding_params.update(codec="png")
    result = context._rc_present(force_sync=True)
    assert result["encoding"] == "png"
    assert result["format"] == "rgba-u8"
    assert isinstance(result["data"], bytes)
    assert result["data"].startswith(b"\x89PNG")

    # Switch encoding and quality at runtime
    if CAN_JPEG:
        context._encoding_params.update(codec="jpeg", quality=90)
        result = context._rc_present(force_sync=True)
        assert result["encoding"] == "jpeg"
        assert result["data"].startswith(b"\xff\xd8")  # jpeg magic bytes
        context._encoding_params.update(quality=10)
        result_low = context._rc_present(force_sync=True)
        assert len(result_low["data"]) < len(result["data"])

    # And through the full draw pipeline: draw() returns the encoded bytes
    context._encoding_params.update(codec="png")
    data = canvas.draw()
    assert isinstance(data, bytes)
    assert data.startswith(b"\x89PNG")


def test_bitmap_context_present_array_no_copy():
    # With codec "array", the bitmap is passed through as-is: no copy, no
    # stride handling - also when it is a strided view.
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("bitmap")

    big = get_test_bitmap(128, 48)
    strided = big[:, ::2]  # non-contiguous view
    assert not strided.flags.contiguous
    context.set_bitmap(strided)

    result = context._rc_present(force_sync=True)
    assert result["encoding"] == "array"
    assert result["data"] is strided  # passed through without copying
    assert np.all(result["data"] == strided)


def test_bitmap_context_present_encoding_unknown():
    # Requesting an encoding the context cannot produce fails at present time
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("bitmap")
    context.set_bitmap(get_test_bitmap(16, 16))
    context._encoding_params.update(codec="bogus")
    with pytest.raises(RuntimeError, match="Unknown bitmap present encoding"):
        context._rc_present(force_sync=True)


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_wgpu_context_present_encoding():
    # bitmap -> wgpu -> wgpu -> bitmap roundtrip, with the inner context
    # encoding the frame during present (directly from the mapped GPU buffer)
    canvas = CanvasWithExplicitPresentInfo({"method": "bitmap", "formats": ["rgba-u8"]})
    context = canvas.get_context(BitmapContextToWgpuAndBackToBitmap)
    inner_context = context._wgpu_context

    bitmap = get_test_bitmap(*canvas.get_physical_size())
    context.set_bitmap(bitmap)

    # Raw bitmap by default
    result = canvas.draw()
    assert isinstance(result, np.ndarray)
    assert np.all(result == bitmap)

    # png, encoded by the context during present
    inner_context._encoding_params.update(codec="png")
    result = canvas.draw()
    assert isinstance(result, bytes)
    assert result.startswith(b"\x89PNG")

    # Switch to jpeg at runtime
    if CAN_JPEG:
        inner_context._encoding_params.update(codec="jpeg", quality=80)
        result = canvas.draw()
        assert result.startswith(b"\xff\xd8")  # jpeg magic bytes

    # Strided array from the downloader: with keep256stride=True the padded
    # (256-byte aligned) rows are kept. Use a width where rows get padded.
    canvas.set_physical_size(50, 50)
    bitmap = get_test_bitmap(50, 50)
    context.set_bitmap(bitmap)
    inner_context._encoding_params.update(codec="array", keep256stride=True)
    result = canvas.draw()
    assert isinstance(result, np.ndarray)
    assert not result.flags.contiguous
    assert result.base is not None
    assert np.all(result == bitmap)

    # Back to contiguous (the default)
    inner_context._encoding_params.update(keep256stride=False)
    result = canvas.draw()
    assert result.flags.contiguous
    assert np.all(result == bitmap)


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_wgpu_context_present_encoding_unknown(caplog):
    # An unknown codec on the wgpu context is reported as a present error:
    # the error is logged (not raised), and the draw is skipped.
    canvas = CanvasWithExplicitPresentInfo({"method": "bitmap", "formats": ["rgba-u8"]})
    context = canvas.get_context(BitmapContextToWgpuAndBackToBitmap)
    inner_context = context._wgpu_context

    context.set_bitmap(get_test_bitmap(*canvas.get_physical_size()))
    inner_context._encoding_params.update(codec="bogus")
    canvas.draw()
    assert "Unknown bitmap present encoding" in caplog.text


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_wgpu_context():
    # Create canvas and attach our special adapter canvas
    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context(BitmapContextToWgpuAndBackToBitmap)
    assert isinstance(context, BitmapContextToWgpuAndBackToBitmap)
    assert isinstance(context, BitmapContext)

    # Create and set bitmap
    bitmap = get_test_bitmap(*canvas.get_physical_size())
    context.set_bitmap(bitmap)

    # Draw! The primary context will upload the bitmap to a wgpu texture,
    # and the wrapped context will then download it to a bitmap again.
    # So this little line here touches quite a lot of code. In the end, the bitmap
    # should be unchanged, because the adapter assumes that the incoming bitmap
    # is in the sRGB colorspace.
    result = canvas.draw()

    assert isinstance(result, np.ndarray)
    assert result.dtype == np.uint8
    assert np.all(result == bitmap)

    # Now we change the size

    bitmap = get_test_bitmap(50, 50)
    context.set_bitmap(bitmap)

    result = np.asarray(canvas.draw())
    assert result.shape != bitmap.shape
    assert result.shape[1] == canvas.get_physical_size()[0]
    assert result.shape[0] == canvas.get_physical_size()[1]


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_wgpu_context_hdr():
    # Create canvas with float16 texture format
    canvas = ManualOffscreenRenderCanvas(format="rgba-f16")
    context = canvas.get_context(BitmapContextToWgpuAndBackToBitmap)

    bitmap = get_test_bitmap(*canvas.get_physical_size())
    context.set_bitmap(bitmap)
    result = canvas.draw()

    assert isinstance(result, np.ndarray)
    assert result.dtype == np.float16
    assert result.shape == bitmap.shape
    assert np.all(result * 255 == bitmap)


@pytest.mark.skipif(not can_use_wgpu_lib, reason="Needs wgpu lib")
def test_wgpu_context_view_formats():
    # A format passed to configure() must reach the present texture, or a view
    # in that format cannot be created and the argument silently does nothing.
    import wgpu

    device = wgpu.utils.get_default_device()
    usage = wgpu.TextureUsage.RENDER_ATTACHMENT | wgpu.TextureUsage.TEXTURE_BINDING

    canvas = ManualOffscreenRenderCanvas()
    context = canvas.get_context("wgpu")
    context.configure(
        device=device,
        format=wgpu.TextureFormat.rgba8unorm_srgb,
        usage=usage,
        view_formats=[wgpu.TextureFormat.rgba8unorm],
    )

    try:
        texture = context.get_current_texture()
    except NotImplementedError:
        # create_texture() itself refuses view_formats: that is pygfx/wgpu-py#832,
        # which is not in a wgpu release yet. Fail rather than skip -- a skip
        # would leave this pass-through unverified while CI stayed green, and
        # this test is the thing that tells us when the release lands.
        pytest.fail(
            f"wgpu {wgpu.__version__} does not implement create_texture(view_formats=..),"
            " which this needs; see pygfx/wgpu-py#832"
        )

    assert texture.format == wgpu.TextureFormat.rgba8unorm_srgb
    # The declared format is viewable: this is what the parameter is for.
    assert texture.create_view(format=wgpu.TextureFormat.rgba8unorm) is not None

    # Without it, the same view is rejected -- so the assertion above is
    # testing the plumbing rather than something the backend allows anyway.
    canvas2 = ManualOffscreenRenderCanvas()
    context2 = canvas2.get_context("wgpu")
    context2.configure(
        device=device, format=wgpu.TextureFormat.rgba8unorm_srgb, usage=usage
    )
    texture2 = context2.get_current_texture()
    with pytest.raises(wgpu.GPUValidationError, match="view format"):
        texture2.create_view(format=wgpu.TextureFormat.rgba8unorm)


if __name__ == "__main__":
    run_tests(globals())
