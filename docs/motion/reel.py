import sys,cairo,random,math
labels='纵向翻转 轴向翻滚 复合翻转 出现 待命 靠近 轻触 休眠 唤醒 聆听 回应 改口 需要澄清 静音 思考 执行 核验 等待授权 已核验 提醒 停止中 待回执 未完成 拖起 落定 让位 收起'.split()
def text(c,x,y,s,n,lit=1):
 c.select_font_face('Noto Sans CJK SC');c.set_font_size(n);c.set_source_rgb(lit,lit,lit);c.move_to(x,y);c.show_text(s)
base=cairo.ImageSurface(cairo.FORMAT_RGB24,960,540);c=cairo.Context(base);c.set_source_rgb(.016,.021,.031);c.paint()
random.seed(37)
for i in range(1500):
 c.set_source_rgba(.7,.8,1,random.uniform(.03,.38));c.arc(random.random()*960,random.random()*540,random.uniform(.1,.72),0,6.29);c.fill()
text(c,45,53,'KouWen',25);text(c,738,49,'自由翻转    /    样片',15,.75)
text(c,45,491,'虚空叩问     /     视界',15,.72)
frame=0
while key:=sys.stdin.buffer.read(1):
 b=bytearray(sys.stdin.buffer.read(500*400*4));layer=cairo.ImageSurface.create_for_data(b,cairo.FORMAT_ARGB32,500,400)
 out=cairo.ImageSurface(cairo.FORMAT_RGB24,960,540);c=cairo.Context(out);c.set_source_surface(base);c.paint()
 c.set_source_surface(layer,230,49);c.paint()
 label=labels[key[0]];text(c,480-len(label)*13,455,label,26)
 text(c,813,491,'桌宠  /  80 px',13,.68)
 c.save();c.translate(816,397);c.scale(.16,.16);c.set_source_surface(layer);c.get_source().set_filter(cairo.FILTER_BEST);c.paint();c.restore()
 c.set_source_rgb(.28,.30,.32);c.rectangle(45,510,870,1);c.fill();c.set_source_rgb(.98,.88,.77);c.rectangle(45,510,870*min(1,(frame+1)/732),2);c.fill()
 sys.stdout.buffer.write(out.get_data());frame+=1
print(frame,file=sys.stderr)
