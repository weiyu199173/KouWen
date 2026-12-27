"""Read the paired official Desktop's scalar cosmetic preferences.

This is a local visual cache, not a settings writer or permission source.
No socket, browser, profile, key, input, screen or audio access.
"""
import json
import os
import stat
from pathlib import Path

_FIELDS=("translucency","intensity","reduce","follow","size","flow","range","rate")
_OPTIONAL={"size":(65,135),"flow":(0,350),"range":(0,180),"rate":(50,150)}

def _owned_directory(path,private=False):
    state=path.lstat()
    return (path.resolve(strict=True)==path and stat.S_ISDIR(state.st_mode)
            and state.st_uid==os.getuid()
            and (stat.S_IMODE(state.st_mode)==0o700 if private else not state.st_mode&0o022))

def _pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate preference")
        result[key]=value
    return result

def appearance_value(value):
    if (type(value) is not dict or not set(_FIELDS[:4]) <= set(value) <= set(_FIELDS)
            or type(value["translucency"]) is not int or not 0<=value["translucency"]<=100
            or type(value["intensity"]) is not int or not 35<=value["intensity"]<=145
            or type(value["reduce"]) is not bool or type(value["follow"]) is not bool
            or any(k in value and (type(value[k]) is not int or not lo<=value[k]<=hi) for k,(lo,hi) in _OPTIONAL.items())):
        return None
    return {key:value.get(key,100) if key in _OPTIONAL else value[key] for key in _FIELDS}

def read_official_appearance(data_root):
    """Fixed owner-only cache. Absent/unknown never supplies a new value."""
    fd=None
    try:
        if not isinstance(data_root,Path) or not data_root.is_absolute() or not _owned_directory(data_root):
            return None
        parent=data_root/"kouwen";directory=parent/"appearance"
        if not _owned_directory(parent) or not _owned_directory(directory,private=True):
            return None
        fd=os.open(directory/"accepted.json",os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        s=os.fstat(fd)
        if (not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1
                or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<=256):
            return None
        raw=os.read(fd,257)
        if len(raw)!=s.st_size or len(raw)>256:
            return None
        if not _owned_directory(directory,private=True):
            return None
        return appearance_value(json.loads(raw.decode("utf-8"),object_pairs_hook=_pairs))
    except (OSError,AttributeError,UnicodeError,ValueError,TypeError,RecursionError):
        return None
    finally:
        if fd is not None:os.close(fd)
