"""Isolated Xvfb synthetic target only; real provider wire and parser, no network."""
import asyncio,base64,json,os,sys
from io import BytesIO
from unittest.mock import patch
import httpx
from PIL import Image
from freefall.config import Config
from freefall.types import Frame,Message
from freefall.commands import PIXELS,NORM1000
from freefall.providers import _http
from computer_engine.runtime.chained_trial import parse_c3_line,c3_coordinate_prompt
from computer_engine.runtime.direct_first_provider import BASE_URL,NAME,KEY_SLOT,describe_direct_first,reserve_direct_first

data=sys.stdin.buffer.read()
im=Image.open(BytesIO(data))
assert im.format=="JPEG"
frame=Frame(data,im.width,im.height,0.)

async def synthetic_plan(space,verb):
    with patch.dict(os.environ,{KEY_SLOT:"isolated-fixture-only"},clear=True):
        cfg=Config(provider=NAME,key_envs={"deepseek":[KEY_SLOT]},base_urls={"deepseek":BASE_URL},coordinate_space=space)
        p=reserve_direct_first(cfg,describe_direct_first(cfg),owner_current=lambda:True)
        assert p is not None
        p._kouwen_c3_coordinate_frame=True
        async def respond(req):
            body=json.loads(await req.aread())
            prompt=body["messages"][0]["content"]
            assert f"{frame.width} pixels wide and {frame.height} pixels high" in prompt
            if space==PIXELS:assert "actual JPEG pixels" in prompt and "1000*px/" not in prompt
            pic=next(b["image_url"]["url"] for b in body["messages"][1]["content"] if b["type"]=="image_url")
            posted=base64.b64decode(pic.split(",",1)[1])
            assert posted==data
            captured=Image.open(BytesIO(posted))
            r,g,b=captured.split()
            mask=Image.merge("RGB",(r,g,b)).convert("L",(0.25,-0.5,0.25,0))
            left,top,right,bottom=mask.point(lambda v:255 if v>90 else 0).getbbox()
            assert 15<=right-left<=40 and 15<=bottom-top<=40
            if space==PIXELS:x,y=(left+right-1)//2,(top+bottom-1)//2
            else:x,y=round(500*(left+right)/frame.width),round(500*(top+bottom)/frame.height)
            line=f"click {x} {y} left" if verb=="click" else f"circle {x} {y} 25"
            content=json.dumps(dict(v=2,route="C",target="new",relation="new",goal="isolated target",proposal=line))
            def chunk(delta,reason=None):
                return "data: "+json.dumps({"choices":[{"index":0,"delta":delta,"finish_reason":reason}]})+"\n\n"
            return httpx.Response(200,headers={"content-type":"text/event-stream"},content=
                chunk({"role":"assistant","content":content})+chunk({},"stop")+"data: [DONE]\n\n")
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            with patch.object(_http,"client",return_value=client):
                result="".join([d async for d in p.stream([Message("system",c3_coordinate_prompt(space)),
                    Message("user","isolated synthetic target")],images=[frame],full_completion=True)])
                assert p.timing.full_completion_verified
        parsed=json.loads(result)
        assert parsed["route"]=="C"
        cmd=parse_c3_line(parsed["proposal"],frame,space)
        assert cmd is not None
        return cmd.raw

async def main():
    for space,verb in ((NORM1000,"click"),(PIXELS,"click"),(PIXELS,"circle")):
        print(await synthetic_plan(space,verb))
asyncio.run(main())
