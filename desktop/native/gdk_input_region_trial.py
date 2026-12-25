"""Optional QA-only own GDK3 input-region backend at scale one.

The desktop's optional gi-cairo foreign module need not be installed.
Use GTK's public C ABI plus the verified PyGObject GObject capsule getter,
never a guessed address. No XID/region comes from a new external source.
"""
import ctypes as C
from contextlib import contextmanager

from .x11_pet_shape import bind, spans

# Upstream pygobject-object.c at tags 3.48.2 and 3.50.0 implements
# __gpointer__ as PyCapsule_New(self->obj, NULL, NULL). Reject other
# versions until that actual source/ABI has been independently checked.
VERSIONS = frozenset(("3.48.2", "3.50.0"))


class _Rectangle(C.Structure):
    _fields_ = [(k, C.c_int) for k in ('x', 'y', 'width', 'height')]


class RegionABI:
    def __init__(self):
        lib = C.CDLL('libcairo.so.2')
        ptr = C.c_void_p
        self.create = bind(lib, 'cairo_region_create', ptr, [])
        self.rectangles = bind(lib, 'cairo_region_create_rectangles', ptr,
                               [C.POINTER(_Rectangle), C.c_int])
        self.status = bind(lib, 'cairo_region_status', C.c_int, [ptr])
        self.destroy = bind(lib, 'cairo_region_destroy', None, [ptr])
        self.equal = bind(lib, 'cairo_region_equal', C.c_int, [ptr,ptr])

    @contextmanager
    def region(self, rows):
        # Explicit non-NULL empty region: NULL would remove ShapeInput
        # and make the full transparent carrier accept input.
        rects = (_Rectangle * len(rows))(*(_Rectangle(*r) for r in rows))
        handle = self.rectangles(rects, len(rows)) if rows else self.create()
        if not handle:
            raise RuntimeError('cairo region unavailable')
        try:
            if self.status(handle) != 0:
                raise RuntimeError('cairo region invalid')
            yield handle
        finally:
            self.destroy(handle)


    def matches(self, requested, observed):
        with self.region(requested) as left, self.region(observed) as right:
            return self.equal(left,right) == 1


class _GdkABI:
    def __init__(self):
        lib = C.CDLL('libgdk-3.so.0')
        ptr = C.c_void_p
        self.lookup = bind(lib, 'gdk_x11_window_lookup_for_display', ptr, [ptr, C.c_ulong])
        self.xid = bind(lib, 'gdk_x11_window_get_xid', C.c_ulong, [ptr])
        self.display = bind(lib, 'gdk_window_get_display', ptr, [ptr])
        self.destroyed = bind(lib, 'gdk_window_is_destroyed', C.c_int, [ptr])
        self.scale = bind(lib, 'gdk_window_get_scale_factor', C.c_int, [ptr])
        self.apply = bind(lib, 'gdk_window_input_shape_combine_region', None,
                          [ptr, ptr, C.c_int, C.c_int])
        cairo = RegionABI()
        self.region, self.matches = cairo.region, cairo.matches
        self.capsule_valid = bind(C.pythonapi, 'PyCapsule_IsValid', C.c_int,
                                  [C.py_object, C.c_char_p])
        self.capsule_get = bind(C.pythonapi, 'PyCapsule_GetPointer', ptr,
                                [C.py_object, C.c_char_p])

    def pointer(self, obj):
        capsule = obj.__gpointer__
        if self.capsule_valid(capsule, None) != 1:
            raise RuntimeError('invalid GObject capsule')
        pointer = self.capsule_get(capsule, None)
        if not pointer:
            raise RuntimeError('missing GObject pointer')
        return pointer


def _one(value):
    return type(value) is int and value == 1


class GdkRegionTrial:
    """Native in-process capability; only the read-only QA launcher creates it."""
    def __init__(self, abi, window_class, display_class):
        self.abi = abi
        self.window_class = window_class
        self.display_class = display_class
        self.server = None
        self.owner = None
        self.retired = False

    def authorize(self, server):
        if self.server is not None:
            raise RuntimeError('GDK trial already bound')
        self.server = server

    def bind(self, server, window, view, native, disp, xid, read_shape):
        if self.server is not server or self.owner is not None or self.retired:
            raise RuntimeError('GDK trial owner invalid')
        # These references keep the actual GObjects alive. Only the exact
        # already-realized own top-level created by the original runner is
        # eligible. Never dereference an XID acquired from user/web input.
        self.owner = (window, view, native, disp, xid)
        self.read_shape = read_shape
        self._owner_pointer()

    def _owner_pointer(self):
        window, view, native, disp, xid = self.owner
        if (not isinstance(native, self.window_class)
                or not isinstance(disp, self.display_class)
                or type(xid) is not int or xid <= 0
                or window.get_window() is not native
                or native.is_destroyed() or not native.has_native()
                or native.get_display() is not disp or native.get_xid() != xid):
            raise RuntimeError('GDK trial owner invalid')
        # Verify both GDK lookups still identify this exact own wrapper
        # before calling any pointer-based mutation. Keep the wrappers
        # alive for the complete synchronous call.
        if self.window_class.lookup_for_display(disp, xid) is not native:
            raise RuntimeError('GDK trial lookup mismatch')
        abi = self.abi
        winptr, displayptr = abi.pointer(native), abi.pointer(disp)
        if (abi.lookup(displayptr, xid) != winptr
                or abi.xid(winptr) != xid or abi.display(winptr) != displayptr
                or abi.destroyed(winptr) != 0):
            raise RuntimeError('GDK trial native lookup mismatch')
        return winptr

    def unit_scale(self, winptr):
        window, view, native, disp, xid = self.owner
        return (_one(native.get_scale_factor()) and _one(view.get_scale_factor())
                and _one(self.abi.scale(winptr)))

    def _apply(self, winptr, rows):
        disp = self.owner[3]
        with self.abi.region(rows) as region:
            # The public GDK implementation both caches the region in its
            # own GdkWindow and applies the backend shape. Same GDK display,
            # same thread, same own surface; do not write through Xext too.
            disp.error_trap_push()
            try:
                self.abi.apply(winptr, region, 0, 0)
                disp.sync()
            finally:
                error = disp.error_trap_pop()
            if type(error) is not int or error != 0:
                raise RuntimeError('GDK trial apply unconfirmed')
        # Safety check via the original private X Shape connection. Verify
        # exact pixel union, not number/order of rectangles (Cairo can merge).
        # X-server result is NOT Mutter's global pointer routing ACK.
        if self._owner_pointer()!=winptr or not self.abi.matches(rows,self.read_shape(self.owner[4])):
            raise RuntimeError('GDK trial input raster unconfirmed')

    def set(self, areas=(), scale=1):
        if self.retired or self.owner is None:
            raise RuntimeError('GDK trial unavailable')
        ptr = self._owner_pointer()
        if not _one(scale) or not self.unit_scale(ptr):
            # Empty remains empty at every scale. No guessed conversion.
            self.retired = True
            self._apply(ptr, ())
            raise RuntimeError('GDK trial only supports scale one')
        self._apply(ptr, spans(areas, 1))

    def retire(self):
        self.retired = True


def prepare():
    import gi
    if gi.__version__ not in VERSIONS:
        raise RuntimeError('unverified PyGObject capsule ABI')
    gi.require_version('Gdk', '3.0')
    gi.require_version('GdkX11', '3.0')
    from gi.repository import GdkX11
    return GdkRegionTrial(_GdkABI(), GdkX11.X11Window, GdkX11.X11Display)
