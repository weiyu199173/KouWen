"""Projection of existing native ink events into the same authorized frame."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite
from typing import Protocol
@dataclass(frozen=True)
class FrameMapping:
    generation:str
    seq:int
    pixels:tuple[int,int]
    region:tuple[float,float,float,float]
    clips:tuple[tuple[float,float,float,float],...]
@dataclass(frozen=True)
class InkMark:
    shape:str
    rect:tuple[float,float,float,float]
    clips:tuple[tuple[float,float,float,float],...]
    ttl_ms:int
    text:str|None
class Overlay(Protocol):
    def render(self,mark:InkMark)->bool: ...
    def clear(self)->bool: ...
def _num(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not isfinite(x):raise ValueError('invalid geometry')
    return float(x)
def project(event,frame,*,generation,seq):
    if generation!=frame.generation or seq!=frame.seq or not frame.clips:return None
    try:
        shape=event['shape'];params=event['params']
        if shape not in ('circle','rect','arrow','line','text','clear') or not isinstance(params,dict):return None
        if shape=='clear':return InkMark(shape,(0,0,0,0),frame.clips,0,None)
        pw,ph=map(_num,frame.pixels);rx,ry,rw,rh=map(_num,frame.region)
        if min(pw,ph,rw,rh)<=0:return None
        x,y=map(_num,(params.get('x',0),params.get('y',0)))
        w=_num(params['w']) if 'w' in params else (_num(params['r'])*2 if 'r' in params else 40)
        h=_num(params.get('h',w))
        if min(w,h)<0 or x>pw or y>ph or x+w<0 or y+h<0:return None
        rect=(rx+x*rw/pw,ry+y*rh/ph,w*rw/pw,h*rh/ph)
        ttl=event.get('ttl_ms',1200)
        if isinstance(ttl,bool) or not isinstance(ttl,int) or ttl<=0:return None
        text=params.get('text')
        if text is not None and not isinstance(text,str):return None
        return InkMark(shape,rect,frame.clips,ttl,text)
    except (KeyError,TypeError,ValueError,OverflowError):return None
def show(event,frame,overlay,*,generation,seq):
    mark=project(event,frame,generation=generation,seq=seq)
    if mark is None:return False
    return overlay.clear() if mark.shape=='clear' else overlay.render(mark)
