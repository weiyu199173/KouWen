"""Pure logical-desktop geometry, not screen capture or input.

Adapted from Freefall MIT PillPlacement/ActivityIndicator and MiniSkydive
Apache-2.0 FloatingBarPlacement. Keep both upstream notices with distribution.
All rectangles are global logical points, top-left origin (negative monitor
origins allowed); native platform converts physical pixels separately.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Rect:
    x: float; y: float; width: float; height: float
    def __post_init__(self):
        if not all(isfinite(v) for v in (self.x,self.y,self.width,self.height)) or self.width <= 0 or self.height <= 0:
            raise ValueError('invalid logical rectangle')
    @property
    def right(self):return self.x+self.width
    @property
    def bottom(self):return self.y+self.height
    def overlap(self, other):
        return max(0,min(self.right,other.right)-max(self.x,other.x))*max(0,min(self.bottom,other.bottom)-max(self.y,other.y))
    def distance2(self, point):
        x,y=point
        return max(self.x-x,0,x-self.right)**2+max(self.y-y,0,y-self.bottom)**2


def owner(point, screens):
    """One display, tie first, nearest when off-screen; no duplicated pill."""
    return min(range(len(screens)),key=lambda i:screens[i].distance2(point)) if screens else None


def _clamp(v,lo,hi):return min(max(v,lo),max(lo,hi))


def fit(origin,size,visible):
    """Move only, never resize against live native content."""
    w,h=size
    return (_clamp(origin[0],visible.x,visible.right-w),_clamp(origin[1],visible.y,visible.bottom-h))


def restore(saved,size,primary,displays,anchor_size=None):
    """Saved floating bar: most overlap, otherwise visible primary fallback."""
    fallback=fit((primary.x+(primary.width-size[0])/2, primary.y+18),size,primary)
    if saved is None or not all(isfinite(v) for v in saved):return fallback
    bar=Rect(*saved,*(anchor_size or size))
    chosen=max(displays,key=bar.overlap,default=None)
    return fit(saved,size,chosen) if chosen and bar.overlap(chosen)>0 else fallback


def pill_origin(body_center,size,visible,drop,margin=8):
    """Keep its trailing stop/approval controls visible; flip above if needed."""
    x,y=body_center;w,h=size
    left,right=visible.x+margin,visible.right-margin
    top,bottom=visible.y+margin,visible.bottom-margin
    xx=right-w if w>=right-left else _clamp(x-w/2,left,right-w)
    yy=y+drop-h/2
    if yy+h>bottom:yy=y-drop-h/2
    return xx,_clamp(yy,top,bottom-h)


def capsule_origin(size,visible,front=None,gap=8):
    """Companion hidden: stop affordance outside front window when possible."""
    w,h=size
    if front:
        for xy in ((front.x,front.bottom+gap),(front.x,front.y-gap-h),(front.x-gap-w,front.bottom-h),(front.right+gap,front.bottom-h)):
            x=_clamp(xy[0],visible.x+gap,visible.right-gap-w)
            y=_clamp(xy[1],visible.y+gap,visible.bottom-gap-h)
            r=Rect(x,y,w,h)
            if r.right<=visible.right and r.bottom<=visible.bottom and r.overlap(front)==0:return x,y
    return fit((visible.x+gap,visible.bottom-gap-h),size,visible)


def annotation_origin(preferred,size,visible,obstacles):
    """Nearest feasible label location (Mini SkydiveScreenLabelLayer).

    Keep actual target and measured interactive controls in obstacles. If no
    space, return None: caller may retire an old decoration, never hide Stop.
    """
    w,h=size
    if w>visible.width or h>visible.height:return None
    px,py=fit(preferred,size,visible)
    boxes=tuple(obstacles)
    rows={py}
    for r in boxes:
        rows.update((_clamp(r.y-h,visible.y,visible.bottom-h),_clamp(r.bottom,visible.y,visible.bottom-h)))
    best=None; distance=float('inf')
    for y in sorted(rows):
        if abs(y-py)>=distance:continue
        row=[r for r in boxes if r.y<y+h and r.bottom>y]
        columns={px}
        for r in row:
            columns.update((_clamp(r.x-w,visible.x,visible.right-w),_clamp(r.right,visible.x,visible.right-w)))
        for x in sorted(columns):
            r=Rect(x,y,w,h)
            delta=((x-px)**2+(y-py)**2)**.5
            if delta<distance and not any(r.overlap(o)>0 for o in row):
                best=(x,y);distance=delta
    return best
