"""One actual local native risk confirmation for an explicit future task."""
from datetime import datetime
import json,time
import threading
from .official_schedule_authority import _utc


def present_schedule_approval(proposal,current):
    # All GTK calls are on the existing GTK owner thread. The root worker
    # never blocks the Host lock while the user can Stop or close the app.
    from gi.repository import Gtk,GLib
    done=threading.Event();result=[];view=[None]
    def show():
        if done.is_set() or not current():done.set();return False
        d=Gtk.Dialog(title="确认长期任务",modal=True,flags=0)
        view[0]=d
        d.add_button("取消",Gtk.ResponseType.CANCEL)
        d.add_button("确认计划",Gtk.ResponseType.ACCEPT)
        body=d.get_content_area();body.set_spacing(12);body.set_border_width(16)
        modern=proposal.schedule_timing is not None
        if modern:
            timing=json.loads(proposal.schedule_timing);target=json.loads(proposal.schedule_target)
            k=timing["kind"]
            if k=="at":timing_desc="指定时间 "+timing["at"]
            elif k in ("after","every"):timing_desc=("延时" if k=="after" else "每隔")+str(timing[k+"_seconds"])+" 秒"
            elif k=="daily":timing_desc="每日 "+timing[k]["time"]+"（"+timing[k]["time_zone"]+"）"
            elif k=="weekly":
                days="、".join("周"+"一二三四五六日"[d-1] for d in timing[k]["weekdays"])
                timing_desc=days+" "+timing[k]["time"]+"（"+timing[k]["time_zone"]+"）"
            elif k=="cron":timing_desc="Cron "+timing[k]["expression"]+"（"+timing[k]["time_zone"]+"）"
            else:timing_desc="RRULE "+timing[k]
            target_desc={"new_once":"首次新建并续接同一官方会话","new":"每次新官方会话","session":"使用此前选择的长期任务会话："+target.get("title","")}[target["kind"]]
            desc=("任务："+proposal.title+"\n"+proposal.goal+"\n规则："+timing_desc+"\n会话："+target_desc+
                  "\n使用现有官方模型配置，可能计费。此次只授权文字任务；不授予屏幕、输入、文件或额外工具权限。"
                  "\n以下设置此次授权最晚截止（从现在起）：")
        else:
            local=datetime.fromisoformat(proposal.at.replace("Z","+00:00")).astimezone()
            desc=("任务："+proposal.title+"\n"+proposal.goal+"\n执行："+local.strftime("%Y-%m-%d %H:%M:%S %Z")+
                "（"+proposal.at+"）\n本次为单次文字长任务，使用现有官方模型配置，可能计费。"
                "\n不授予屏幕、输入、文件或额外工具权限；退出叩问即撤本机执行权。"
                "\n设定此次授权最晚截止（计划时间后）：")
        label=Gtk.Label(label=desc)
        label.set_line_wrap(True);label.set_max_width_chars(64);label.set_xalign(0)
        body.pack_start(label,True,True,0)
        row=Gtk.Box(spacing=8);spin=Gtk.SpinButton.new_with_range(1,5256000,1);spin.set_value(43200 if modern else 1440)
        row.pack_start(spin,False,False,0);row.pack_start(Gtk.Label(label="分钟（可调整）"),False,False,0)
        body.pack_start(row,False,False,0)
        restart=None
        if modern:
            restart=Gtk.CheckButton(label="同一已选档案和官方计划在重启后仍获准；离线期间不补执行旧任务")
            restart.set_active(False);body.pack_start(restart,False,False,0)
        def respond(_dialog,response):
            if not done.is_set() and response==Gtk.ResponseType.ACCEPT and current():
                if modern:result.append({"expiresMs":int(time.time()*1000)+spin.get_value_as_int()*60000,
                                          "allowRestart":restart.get_active() is True})
                else:result.append(_utc(proposal.at)+spin.get_value_as_int()*60000)
            done.set();view[0]=None;d.destroy()
        d.connect("response",respond);d.connect("destroy",lambda *_:done.set())
        d.show_all();d.present();return False
    GLib.idle_add(show)
    while not done.wait(.12):
        if not current():
            done.set()
            def close():
                d=view[0];view[0]=None
                if d is not None:d.destroy()
                return False
            GLib.idle_add(close);return None
    return result[0] if result else None
