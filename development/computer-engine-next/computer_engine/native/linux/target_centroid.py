"""Isolated GTK calibration only. Measure a synthetic magenta square in memory."""
from io import BytesIO
import sys
from PIL import Image
from computer_engine.runtime.chained_trial import parse_c3_line
from freefall.commands import NORM1000

frame=Image.open(BytesIO(sys.stdin.buffer.read()))
assert frame.format=="JPEG"
r,g,b=frame.split()
mask=Image.merge("RGB",(r,g,b)).convert("L",(0.25,-0.5,0.25,0))
left,top,right,bottom=mask.point(lambda v:255 if v>90 else 0).getbbox()
assert 15<=right-left<=40 and 15<=bottom-top<=40
gx=round(500*(left+right)/frame.width)
gy=round(500*(top+bottom)/frame.height)
cmd=parse_c3_line(f"click {gx} {gy} left",frame,NORM1000)
print(gx,gy,cmd.args["x"],cmd.args["y"])
