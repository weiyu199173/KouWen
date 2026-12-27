"""Original Freefall draw grammar to native overlay geometry.

Geometry adapted from Freefall MIT DrawGeometry.swift at 9c899c04.
The upstream parser owns syntax/options; the native renderer owns drawing
state and actual display receipt. No independent desktop renderer here.
"""
from dataclasses import dataclass
from math import hypot,isfinite
from freefall.commands import Command,parse_line
from freefall.draw import ALL_DRAW_VERBS,base_verb
from .ink_projection import FrameMapping
Point=tuple[float,float]
Rect=tuple[float,float,float,float]
@dataclass(frozen=True)
class Placement:
    rect:Rect
    points:tuple[Point,...]=()
    anchor:Point|None=None
@dataclass(frozen=True)
class DrawRequest:
    command:Command
    place:Placement|None
    clips:tuple[Rect,...]
def _bounds(pts):
    xs,ys=zip(*pts)
    return min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)
def _place_box(rect,points=(),anchor=None):
    x,y,w,h=rect
    return Placement(rect,tuple(points),anchor if anchor is not None else (x+w/2,y+h))
def _finite_rect(rect,positive=True):
    return len(rect)==4 and all(type(v) in (int,float) and isfinite(v) for v in rect) and (not positive or min(rect[2:])>0)
def _inset(rect,dx,dy):
    x,y,w,h=rect
    return x+dx,y+dy,w-2*dx,h-2*dy
def _near(p,bounds):
    x,y,w,h=bounds
    return x+12<=p[0]<=x+w-12 and y+12<=p[1]<=y+h-12
def _element(verb,el,bounds):
    x,y,w,h=el;cx,cy=x+w/2,y+h/2
    if verb in ('box','highlight'):return _place_box(_inset(el,-4,-4))
    if verb=='ellipse':return _place_box(_inset(el,-10,-8))
    if verb=='circle':
        r=hypot(w,h)/2+4
        return _place_box((cx-r,cy-r,r*2,r*2))
    if verb=='arrow':
        candidates=[((x if dx<0 else x+w)+dx*90,(y if dy<0 else y+h)+dy*54) for dx,dy in ((-1,-1),(1,-1),(-1,1),(1,1))]
        start=next((p for p in candidates if _near(p,bounds)),candidates[0])
        dx,dy=start[0]-cx,start[1]-cy
        tx=(w/2+6)/abs(dx) if dx else float('inf')
        ty=(h/2+6)/abs(dy) if dy else float('inf')
        t=min(tx,ty,1);end=(cx+dx*t,cy+dy*t)
        return _place_box(_bounds((start,end)),(start,end),start)
    if verb=='step':return _place_box((x-17,cy-13,26,26),anchor=(x-4,cy))
    if verb=='label':return _place_box(el,anchor=(cx,y+h+6))
    if verb in ('card','answer'):return _place_box(el,anchor=(x+w+12,y))
    return None
def place_command(command:Command,frame:FrameMapping,element_rect=None):
    verb=base_verb(command.verb);a=command.args
    pw,ph=frame.pixels;rx,ry,rw,rh=frame.region
    sx,sy=rw/pw,rh/ph
    def point(x,y):return rx+(x+.5)*sx,ry+(y+.5)*sy
    if 'el' in a:return _element(verb,element_rect,frame.region) if element_rect is not None else None
    if verb in ('clear','erase') and 'w' not in a:return None
    if verb=='answer' and 'x' not in a:return None
    if verb in ('box','highlight','ellipse','erase'):return _place_box((rx+a['x']*sx,ry+a['y']*sy,a['w']*sx,a['h']*sy))
    if verb=='circle':
        cx,cy=point(a['x'],a['y']);r=a['r']*sx
        return _place_box((cx-r,cy-r,2*r,2*r))
    if verb in ('line','arrow'):
        pts=(point(a['x1'],a['y1']),point(a['x2'],a['y2']))
        return _place_box(_bounds(pts),pts,pts[0])
    if verb=='stroke':pts=tuple(point(x,y) for x,y in a['pts'])
    elif verb in ('pen','marker'):
        x,y=a['x'],a['y'];p=[point(x,y)]
        for dx,dy in a['moves']:
            x+=dx;y+=dy;p.append(point(x,y))
        pts=tuple(p)
    else:
        x,y=point(a['x'],a['y']);return _place_box((x-13,y-13,26,26),anchor=(x,y))
    return _place_box(_bounds(pts),pts)
def prepare_draw(line,frame,*,element=None,element_table=None,resolve_element=None):
    if not _finite_rect(frame.region) or not frame.clips or not all(_finite_rect(r) for r in frame.clips):return None
    pw,ph=frame.pixels
    if type(pw) is not int or type(ph) is not int or min(pw,ph)<=0:return None
    spec=parse_line(line,width=pw,height=ph,elements=element_table)
    if not isinstance(spec,Command) or spec.verb not in ALL_DRAW_VERBS:return None
    el_rect=None
    if 'el' in spec.args:
        if not isinstance(element,dict) or not resolve_element:return None
        if not spec.args.get('table') or element.get('table')!=spec.args['table'] or element.get('n')!=spec.args['el']:return None
        el_rect=resolve_element(element['table'],element['n'])
        if el_rect is None or not _finite_rect(el_rect):return None
    place=place_command(spec,frame,el_rect)
    if place is None and not (spec.verb=='clear' or spec.verb=='erase' and 'id' in spec.args or spec.verb=='answer' and 'x' not in spec.args):return None
    return DrawRequest(spec,place,frame.clips)
def render_draw(request,native_renderer):
    return request is not None and native_renderer.apply_draw(request) is True
