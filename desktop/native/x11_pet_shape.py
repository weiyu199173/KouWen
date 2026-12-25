"""Set only the GTK window's X Shape *input* region; never synthesize input.

Use the system libXext rather than assuming pycairo's optional GI foreign-type
module is installed. Coordinates from WebKit are GTK logical units.
"""
import ctypes as C
import math


class Rect(C.Structure):
    _fields_ = [('x', C.c_short), ('y', C.c_short), ('w', C.c_ushort), ('h', C.c_ushort)]


def spans(areas, scale):
    if type(scale) is not int or not 1 <= scale <= 4:
        raise ValueError('unsupported window scale')
    rows = []
    for l, t, r, b, rad in areas:
        l, t, r, b, rad = (v*scale for v in (l,t,r,b,rad))
        if not (0 <= l < r <= 4096 and 0 <= t < b <= 4096 and 0 <= rad <= min(r-l,b-t)/2):
            raise ValueError('non-local input region')
        for y in range(math.ceil(t-.5), math.ceil(b-.5)):
            dy = max(t+rad-(y+.5), (y+.5)-(b-rad), 0)
            cut = rad-math.sqrt(max(0,rad*rad-dy*dy))
            x = math.ceil(l+cut-.5); w = math.ceil(r-cut-.5)-x
            if w <= 0: continue
            if rows and (rows[-1][0],rows[-1][2],rows[-1][1]+rows[-1][3]) == (x,w,y):
                rows[-1][3] += 1
            else: rows.append([x,y,w,1])
    return rows


def bind(lib, name, result, args):
    fun = getattr(lib, name); fun.restype = result; fun.argtypes = args
    return fun


class InputShape:
    def __init__(self, display_name):
        x = C.CDLL('libX11.so.6'); ext = C.CDLL('libXext.so.6')
        ptr, pint = C.c_void_p, C.POINTER(C.c_int)
        self.close_display = bind(x,'XCloseDisplay',C.c_int,[ptr])
        self.sync = bind(x,'XSync',C.c_int,[ptr,C.c_int])
        self.replace = bind(ext,'XShapeCombineRectangles',None,
                            [ptr,C.c_ulong,C.c_int,C.c_int,C.c_int,C.POINTER(Rect),C.c_int,C.c_int,C.c_int])
        version = bind(ext,'XShapeQueryVersion',C.c_int,[ptr,pint,pint])
        self.display = bind(x,'XOpenDisplay',ptr,[C.c_char_p])(display_name.encode())
        major, minor = C.c_int(), C.c_int()
        if not self.display or not version(self.display,C.byref(major),C.byref(minor)) or (major.value,minor.value)<(1,1):
            self.close()
            raise RuntimeError('X11 显示不支持透明区域鼠标穿透。')

    def set(self, xid, areas=(), scale=1):
        # xid is a private GTK toplevel, not taken from web or shell input.
        rows = spans(areas, scale)
        rects = (Rect*len(rows))(*(Rect(*r) for r in rows))
        self.replace(self.display,xid,2,0,0,rects,len(rows),0,0) # ShapeInput, ShapeSet, Unsorted
        self.sync(self.display,0)

    def input_rectangle_count(self, xid):
        # Diagnostic only: query ShapeInput on our already-owned XID.
        # The returned rectangle coordinates are never dereferenced.
        if not self.display or type(xid) is not int or xid<=0:return None
        try:
            ext=C.CDLL('libXext.so.6');x=C.CDLL('libX11.so.6')
            count,ordering=C.c_int(-1),C.c_int(0)
            get=bind(ext,'XShapeGetRectangles',C.c_void_p,
                     [C.c_void_p,C.c_ulong,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int)])
            free=bind(x,'XFree',C.c_int,[C.c_void_p])
            ptr=get(self.display,xid,2,C.byref(count),C.byref(ordering))
            if ptr:free(ptr)
            return count.value if 0<=count.value<=65535 else None
        except (OSError,AttributeError,TypeError,ValueError):return None

    def own_region_rows(self, xid):
        # Explicit scale-one GDK A/B verification only. The caller has already
        # rechecked the same live own GdkWindow/XID; these private rectangles
        # are compared in memory, never returned via a diagnostic or Host.
        if not self.display or type(xid) is not int or xid<=0:
            raise RuntimeError('own input shape unavailable')
        ext=C.CDLL('libXext.so.6');x=C.CDLL('libX11.so.6')
        count,ordering=C.c_int(-1),C.c_int(0)
        get=bind(ext,'XShapeGetRectangles',C.POINTER(Rect),
                 [C.c_void_p,C.c_ulong,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int)])
        free=bind(x,'XFree',C.c_int,[C.c_void_p])
        ptr=get(self.display,xid,2,C.byref(count),C.byref(ordering))
        try:
            if not 0<=count.value<=65535 or (count.value and not ptr):
                raise RuntimeError('own input shape unconfirmed')
            rows=[]
            for i in range(count.value):
                r=ptr[i]
                if not (0<=r.x<r.x+r.w<=4096 and 0<=r.y<r.y+r.h<=4096):
                    raise RuntimeError('own input shape out of bounds')
                rows.append((r.x,r.y,r.w,r.h))
            return rows
        finally:
            if ptr:free(ptr)

    def close(self):
        if self.display:
            self.close_display(self.display); self.display = None
