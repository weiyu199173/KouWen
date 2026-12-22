"""Fixed bundle and AXPress actions; never post keyboard/mouse events or read clipboard."""
import subprocess
import time
from .calculator import Unsupported, Unverified

PATH="/System/Applications/Calculator.app"
BUNDLE="com.apple.calculator"
NAMES={"clear":{"all clear","clear","ac","c","全部清除","清除","全部清除键"},
    "+":{"+","add","addition","plus","加","加号"},
    "-":{"−","-","subtract","subtraction","minus","减","减号"},
    "*":{"×","*","multiply","multiplication","times","乘","乘以"},
    "/":{"÷","/","divide","division","除","除以"},
    "=":{"=","equal","equals","等于","等號","等于号"}}
for i,word in enumerate("zero one two three four five six seven eight nine".split()):
    NAMES[str(i)]={str(i),word,"零一二三四五六七八九"[i]}

class Native:
    def __init__(self):
        import AppKit
        import ApplicationServices
        self.ak=AppKit
        self.ax=ApplicationServices
    def _attribute(self,el,key):
        err,value=self.ax.AXUIElementCopyAttributeValue(el,key,None)
        return value if err==0 else None
    def _running(self):
        return self.ak.NSRunningApplication.runningApplicationsWithBundleIdentifier_(BUNDLE)
    def _valid(self,app):
        return (not app.isTerminated() and app.bundleIdentifier()==BUNDLE and
                app.bundleURL() is not None and str(app.bundleURL().path())==PATH)
    def open_fresh(self,check):
        if not self.ax.AXIsProcessTrusted():
            raise Unsupported("未获 macOS 辅助功能授权；不会请求屏幕录制或绕过授权。")
        if self._running():
            raise Unsupported("计算器已在运行；为保护当前算式，请先自行退出计算器。")
        check()
        subprocess.run(["/usr/bin/open","-a",PATH],check=True,timeout=4,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        end=time.monotonic()+6
        while time.monotonic()<end:
            check()
            apps=self._running()
            if len(apps)>1: raise Unverified("有多个计算器进程。")
            if len(apps)==1 and self._valid(apps[0]) and apps[0].isActive():
                self.app=apps[0]; self.pid=self.app.processIdentifier()
                self.root=self.ax.AXUIElementCreateApplication(self.pid)
                self.ax.AXUIElementSetMessagingTimeout(self.root,1.25)
                win=self._attribute(self.root,"AXFocusedWindow")
                if win is not None:
                    self.window=win
                    return
            time.sleep(.08)
        raise Unsupported("系统计算器没有可验证的前台窗口。")
    def _check(self):
        if (not self._valid(self.app) or not self.app.isActive() or
            self._attribute(self.root,"AXFocusedWindow")!=self.window):
            raise Unverified("用户已切换窗口，未继续操作。")
    def _walk(self):
        self._check()
        stack=[self.window]; count=0
        while stack:
            if count>=220: raise Unverified("计算器界面结构不在支持范围内。")
            el=stack.pop(); count+=1
            yield el
            stack.extend(self._attribute(el,"AXChildren") or [])
    def _names(self,el):
        return {str(x).strip().casefold() for k in ("AXTitle","AXDescription","AXIdentifier")
                if (x:=self._attribute(el,k)) is not None}
    def _find_button(self,key):
        buttons=[el for el in self._walk() if self._attribute(el,"AXRole")=="AXButton" and
                 self._names(el) & NAMES[key] and self._attribute(el,"AXEnabled")]
        if len(buttons)!=1: raise Unverified("计算器按钮不可识别或不唯一。")
        return buttons[0]
    def locate(self,key):
        el=self._find_button(key)
        # Optional: older PyObjC distributions can lack geometry unwrapping.
        try:
            a,p=self.ax.AXValueGetValue(self._attribute(el,"AXPosition"),self.ax.kAXValueCGPointType,None)
            b,s=self.ax.AXValueGetValue(self._attribute(el,"AXSize"),self.ax.kAXValueCGSizeType,None)
            if a and b and s.width>0 and s.height>0:
                return {"screen_x":p.x+s.width/2,"screen_y":p.y+s.height/2,"space":"macos-ax-screen"}
        except (AttributeError,TypeError,ValueError,NotImplementedError): pass
        return {}
    def invoke(self,key):
        el=self._find_button(key)
        self._check()
        if self.ax.AXUIElementPerformAction(el,"AXPress")!=0:
            raise Unverified("系统未确认计算器按钮操作。")
    def display(self):
        values=[]
        for el in self._walk():
            role=self._attribute(el,"AXRole")
            if role not in ("AXStaticText","AXTextField","AXTextArea"): continue
            # Never treat an arbitrary number in history, a button label or a
            # whole window's accessible text as the result display.
            if not self._names(el)&{"display","result","calculator display","lcd","main display","显示","显示屏","结果","顯示","結果"}: continue
            v=self._attribute(el,"AXValue")
            if v is not None: values.append(str(v))
        if len(values)!=1: raise Unverified("未找到唯一且有明确标识的计算器显示框。")
        return values[0]

