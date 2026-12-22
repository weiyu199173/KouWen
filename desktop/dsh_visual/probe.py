"""Interactive offline QA only. The sole target is this process's own test button."""
import os
import tkinter as tk


def check(screen):
    root = tk.Tk()
    root.title("虚空叩问 · 本机输入验证")
    hits = []
    result = 1

    def clicked():
        hits.append(True)
        target.configure(text="收到点击", bg="green")

    target = tk.Button(root, text="测试目标（请勿手动点击）", command=clicked)
    target.pack(padx=60, pady=40)

    def attempt():
        try:
            frame = screen.capture()
            surface = screen.surface
            if (surface.owner != os.getpid() or hits or root.focus_displayof() is None
                    or (root.winfo_screenwidth(), root.winfo_screenheight()) != (surface.width, surface.height)):
                raise ValueError("Focus or scale")
            x = target.winfo_rootx() + target.winfo_width() // 2
            y = target.winfo_rooty() + target.winfo_height() // 2
            if root.winfo_containing(x, y) is not target:
                raise ValueError("Wrong target")
            action = dict(action="click", x=x*frame.width//surface.width, y=y*frame.height//surface.height)
            if not screen.apply(frame, action, lambda: bool(hits)):
                raise ValueError("No input")
            root.after(500, verify, frame, surface)
        except Exception as exc:
            print(f"未通过（{type(exc).__name__}），请核对权限、焦点和缩放。")
            root.destroy()

    def verify(frame, surface):
        nonlocal result
        try:
            after = screen.capture()
            if hits == [True] and screen.surface == surface and frame.png != after.png:
                result = 0
                print("自有窗收到一次点击且新画面有变化。未联网。")
        finally:
            root.destroy()

    def start():
        arm.configure(state="disabled", text="一秒后点击测试目标，Esc 取消")
        root.after(1000, attempt)

    arm = tk.Button(root, text="允许对本窗口发送一次测试点击", command=start)
    arm.pack(pady=12)
    root.bind("<Escape>", lambda _: root.destroy())
    try:
        root.mainloop()
    finally:
        if result:
            print("未取得自有窗点击与画面证据。")
    return result
