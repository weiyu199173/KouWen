"""Translate one narrowly scoped Mandarin calculator grammar, without inferring other tasks."""
import re

NUM = "零一二三四五六七八九"
OPS = {"乘以":"*","乘":"*","除以":"/","加上":"+","加":"+","减去":"-","减":"-"}
READ = re.compile(
    r"(?:请\s*)?(?:帮我\s*)?(?:(?:打开)?(?:系统)?计算器[，,：:\s]*)?(?:算(?:一下)?|计算)\s*"
    r"([0-9零〇一二两三四五六七八九十百]{1,5})\s*(乘以|乘|除以|加上|加|减去|减)\s*"
    r"([0-9零〇一二两三四五六七八九十百]{1,5})[。！!]?"
)

def number(s):
    if s.isascii() and s.isdigit():
        return int(s) if len(s) <= 3 else None
    s = s.replace("两","二").replace("〇","零")
    if s in tuple(NUM):
        return NUM.index(s)
    m = re.fullmatch(r"([一二三四五六七八九])百(?:([一二三四五六七八九])十([一二三四五六七八九])?|零([一二三四五六七八九]))?", s)
    if m:
        a,b,c,d=m.groups()
        return 100*NUM.index(a)+(10*NUM.index(b) if b else 0)+(NUM.index(c or d) if c or d else 0)
    m = re.fullmatch(r"([一二三四五六七八九])?十([一二三四五六七八九])?",s)
    if m:
        a,b=m.groups()
        return 10*(NUM.index(a) if a else 1)+(NUM.index(b) if b else 0)
    return None

def normalize_calculator(s):
    s = s.strip()
    m = READ.fullmatch(s)
    if not m:
        return s
    a, op, b = m.groups()
    n,k=number(a),number(b)
    return f"计算{n}{OPS[op]}{k}" if n is not None and k is not None else s
