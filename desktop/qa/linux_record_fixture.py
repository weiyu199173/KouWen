"""Standalone fictional records window. No control API. Only for an isolated trial."""
from pathlib import Path
import sys
import tkinter as tk


def main(folder):
    path = folder / "records.txt"
    root = tk.Tk()
    root.geometry("1250x260+15+230")
    root.configure(bg="white")
    font = ("DejaVu Sans Mono", -30)

    def label(title, x, y, width):
        obj = tk.Label(root, text=title, font=font, bg="white", fg="black")
        obj.place(x=x, y=y, width=width, height=60)
        return obj

    loaded = path.read_text(encoding="ascii").splitlines() if path.exists() else []
    count = len(loaded)
    status = label("RECORD READY", 20, 5, 450)
    number = label(f"ROWS {count:03d}", 510, 5, 360)
    row = tk.Entry(root, font=font, bg="white", fg="black", insertwidth=0,
                   readonlybackground="white", highlightthickness=0, bd=0)
    row.place(x=30, y=80, width=1190, height=64)
    save = label("SAVE", 30, 165, 220)
    new = label("NEW", 330, 165, 220)

    def focus(event):
        if row["state"] == "normal":
            row.focus_force()
            status.configure(text="RECORD INPUT")

    def commit(event):
        nonlocal count
        if row["state"] != "normal" or not row.get():
            return
        with path.open("a", encoding="ascii") as stream:
            stream.write(row.get()+"\n")
        count += 1
        number.configure(text=f"ROWS {count:03d}")
        row.configure(state="readonly")
        status.configure(text="RECORD SAVED")

    def clear(event):
        if row["state"] == "readonly":
            row.configure(state="normal")
            row.delete(0, "end")
            status.configure(text="RECORD READY")

    if loaded:
        row.insert(0, loaded[-1])
        row.configure(state="readonly")
        status.configure(text="RECORD LOADED")
    row.bind("<Button-1>", focus)
    save.bind("<Button-1>", commit)
    new.bind("<Button-1>", clear)
    root.mainloop()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
