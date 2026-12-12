"""AutoClick cho Windows. Chạy bằng python main.py."""
import ctypes
from ctypes.wintypes import POINT
from itertools import cycle
import sys
import time
import tkinter as tk
from tkinter import ttk


BUTTONS = {"Trái": (2, 4), "Phải": (8, 16), "Giữa": (32, 64)}
KEYS = tuple(f"F{i}" for i in range(1, 13))
UNITS = (3600000, 60000, 1000, 1)
RUNNING_BG = "#15803d"


def interval_ms(parts):
    values = [int(part) for part in parts]
    total = sum(value * unit for value, unit in zip(values, UNITS))
    if min(values) < 0 or total < 1:
        raise ValueError
    return total


class AutoClick:
    def __init__(self, root):
        self.root = root
        self.api = ctypes.windll.user32
        self.api.GetAsyncKeyState.restype = ctypes.c_short
        self.api.GetAncestor.argtypes = (ctypes.c_void_p, ctypes.c_uint)
        self.api.GetAncestor.restype = ctypes.c_void_p
        self.running = False
        self.active_row = None
        self.picking = False
        self.api.MonitorFromPoint.argtypes = (POINT, ctypes.c_uint)
        self.api.MonitorFromPoint.restype = ctypes.c_void_p
        self.previous = (False, False)
        self.click_timer = None
        self.controls = []
        root.title("AutoClick")
        root.resizable(False, False)
        body = ttk.Frame(root, padding=16)
        body.grid()
        interval = ttk.LabelFrame(body, text=" Khoảng cách giữa các lần nhấp ", padding=12)
        interval.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.parts = []
        for col, (label, initial) in enumerate(zip(("Giờ", "Phút", "Giây", "Mili giây"), ("0", "0", "1", "0"))):
            ttk.Label(interval, text=label).grid(row=0, column=col, sticky="w", padx=4)
            var = tk.StringVar(value=initial)
            box = ttk.Spinbox(interval, from_=0, to=9999, width=9, textvariable=var)
            box.grid(row=1, column=col, padx=4)
            self.parts.append(var)
            self.controls.append((box, "normal"))

        def panel(title, col):
            frame = ttk.LabelFrame(body, text=title, padding=10)
            frame.grid(row=1, column=col, pady=12, sticky="nsew")
            return frame

        def choice(frame, row, label, options, initial):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=initial)
            box = ttk.Combobox(frame, values=options, textvariable=var, state="readonly", width=10)
            box.grid(row=row, column=1, padx=(6, 0))
            self.controls.append((box, "readonly"))
            return var

        keys = panel(" Phím tắt ", 0)
        self.start_key = choice(keys, 0, "Bắt đầu  Ctrl +", KEYS, "F2")
        self.stop_key = choice(keys, 1, "Dừng  Ctrl +", KEYS, "F3")
        mouse = panel(" Thao tác chuột ", 1)
        self.button = choice(mouse, 0, "Nút chuột", tuple(BUTTONS), "Trái")
        self.mode = choice(mouse, 1, "Kiểu nhấp", ("Nhấp đơn", "Nhấp đúp"), "Nhấp đơn")
        position = ttk.LabelFrame(body, text=" Chuỗi vị trí nhấp ", padding=10)
        position.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        picker = ttk.Button(position, text="Chọn điểm trên màn hình", command=self.pick)
        picker.grid(row=0, column=0, sticky="w")
        self.controls.append((picker, "normal"))
        ttk.Label(position, text="Di chuột rồi nhấn F8 để thêm từng điểm. Nhấn Esc khi chọn xong.").grid(
            row=2, column=0, columnspan=5, sticky="w")
        self.points = []
        self.markers = []
        self.point_list = tk.Listbox(position, height=4, exportselection=False)
        self.point_list.grid(row=3, column=0, columnspan=4, sticky="ew")
        self.controls.append((self.point_list, "normal"))
        remove = ttk.Button(position, text="Xóa điểm đã chọn", command=self.remove_point)
        remove.grid(row=3, column=4)
        self.controls.append((remove, "normal"))
        clear = ttk.Button(position, text="Xóa tất cả điểm", command=self.clear_points)
        clear.grid(row=4, column=4, pady=3)
        self.controls.append((clear, "normal"))
        self.start_btn = ttk.Button(body, text="Bắt đầu", command=self.start)
        self.start_btn.grid(row=3, column=0, sticky="ew")
        self.stop_btn = ttk.Button(body, text="Dừng", command=self.stop, state="disabled")
        self.stop_btn.grid(row=3, column=1, sticky="ew")
        self.status = tk.StringVar(value="Sẵn sàng")
        ttk.Style(root).configure("Running.TLabel", background=RUNNING_BG, foreground="white")
        self.status_label = ttk.Label(body, textvariable=self.status, padding=(8, 4))
        self.status_label.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.poll_keys()

    def pick(self):
        self.picking = True
        self.f8_down = self.api.GetAsyncKeyState(0x77) < 0
        self.root.withdraw()
        self.overlay = tk.Toplevel(self.root, cursor="crosshair", bg="black")
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True, "-alpha", 0.03)
        left, top, width, height = (self.api.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        self.overlay.geometry(f"{width}x{height}+{left}+{top}")
        self.overlay.focus_force()

    def show_marker(self, x, y):
        marker = tk.Toplevel(self.root)
        marker.overrideredirect(True)
        clear = "#ff00ff"
        marker.attributes("-topmost", True, "-transparentcolor", clear)
        marker.geometry(f"48x48+{x - 24}+{y - 24}")
        canvas = tk.Canvas(marker, bg=clear, highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        canvas.create_oval(6, 6, 42, 42, outline="#63ffb0", fill="#124535", width=3)
        canvas.create_text(24, 24, text=str(len(self.points)), fill="white",
                           font=("Segoe UI", 12, "bold"), tags="number")
        marker.update_idletasks()
        # Set styles on Tk's outer HWND so clicks reach the application underneath.
        hwnd = ctypes.c_void_p(self.api.GetAncestor(marker.winfo_id(), 2))  # GA_ROOT
        ex_style = -20
        click_through = 0x20  # WS_EX_TRANSPARENT on a layered window
        no_activate = 0x08000000
        style = self.api.GetWindowLongW(hwnd, ex_style)
        self.api.SetWindowLongW(hwnd, ex_style, style | click_through | no_activate)
        self.markers.append(canvas)

    def remove_point(self):
        selected = self.point_list.curselection()
        if selected:
            index = selected[0]
            del self.points[index]
            self.point_list.delete(index)
            self.markers.pop(index).master.destroy()
            for number, canvas in enumerate(self.markers[index:], start=index + 1):
                canvas.itemconfigure("number", text=str(number))
            self.status.set(f"Chuỗi có {len(self.points)} điểm")

    def clear_points(self):
        for canvas in self.markers:
            canvas.master.destroy()
        self.markers.clear()
        self.points.clear()
        self.point_list.delete(0, tk.END)
        self.status.set("Đã xóa tất cả điểm")

    def capture_point(self):
        point = POINT()
        if self.api.GetCursorPos(ctypes.byref(point)):
            self.points.append((point.x, point.y))
            self.point_list.insert(tk.END, f"X = {point.x}     Y = {point.y}")
            self.point_list.see(tk.END)
            self.show_marker(point.x, point.y)

    def finish_pick(self):
        self.picking = False
        self.overlay.destroy()
        self.root.deiconify()
        self.status.set(f"Chuỗi có {len(self.points)} điểm")

    def poll_keys(self):
        def held(code):
            return self.api.GetAsyncKeyState(code) < 0

        ctrl = held(0x11)
        current = tuple(ctrl and held(0x70 + KEYS.index(key.get())) for key in (self.start_key, self.stop_key))
        if self.picking:
            f8 = held(0x77)
            if held(0x1B):
                self.finish_pick()
            elif f8 and not self.f8_down:
                self.capture_point()
            self.f8_down = f8
        elif self.running and current[1] and not self.previous[1]:
            self.stop()
        elif current[0] and not self.previous[0]:
            self.start()
        self.previous = current
        self.root.after(15, self.poll_keys)

    def start(self):
        if self.running:
            return
        if self.start_key.get() == self.stop_key.get():
            self.status.set("Hãy chọn hai phím tắt khác nhau.")
            return
        try:
            self.delay = interval_ms([v.get() for v in self.parts])
        except ValueError:
            self.status.set("Nhập số nguyên không âm, tổng thời gian ít nhất 1 ms.")
            return
        targets = self.points.copy()
        if not targets:
            self.status.set("Hãy chọn ít nhất một điểm cho chuỗi.")
            return
        for x, y in targets:
            if not self.api.MonitorFromPoint(POINT(x, y), 0):
                self.status.set(f"Điểm ({x}, {y}) nằm ngoài màn hình.")
                return
        self.targets = cycle(enumerate(targets))
        self.point_list.selection_clear(0, tk.END)
        self.running = True
        self.flags = BUTTONS[self.button.get()]
        self.count = 2 if self.mode.get() == "Nhấp đúp" else 1
        for widget, _ in self.controls:
            widget.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status.set(f"Đang chạy · Nhấn Ctrl + {self.stop_key.get()} để dừng")
        self.status_label.configure(style="Running.TLabel")
        self.schedule()

    def schedule(self):
        self.deadline = time.monotonic_ns() + self.delay * 1000000
        self.wait_click()

    def wait_click(self):
        remaining = (self.deadline - time.monotonic_ns() + 999999) // 1000000
        if remaining > 0:
            self.click_timer = self.root.after(min(remaining, 60000), self.wait_click)
            return
        row, target = next(self.targets)
        if not self.api.SetCursorPos(*target):
            self.stop()
            self.status.set("Đã dừng vì không thể di chuyển con trỏ.")
            return
        for _ in range(self.count):
            for flag in self.flags:
                self.api.mouse_event(flag, 0, 0, 0, 0)
        self.highlight_row(row)
        self.schedule()

    def highlight_row(self, row):
        if self.active_row == row:
            return
        if self.active_row is not None:
            self.point_list.itemconfigure(self.active_row, background="", foreground="")
        self.active_row = row
        if row is not None:
            self.point_list.itemconfigure(row, background=RUNNING_BG, foreground="white")
            self.point_list.see(row)

    def stop(self):
        self.running = False
        if self.click_timer is not None:
            self.root.after_cancel(self.click_timer)
            self.click_timer = None
        for widget, state in self.controls:
            widget.configure(state=state)
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status.set("Đã dừng")
        self.status_label.configure(style="TLabel")
        self.highlight_row(None)


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Ứng dụng này chạy trên Windows.")
    ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    AutoClick(window)
    window.mainloop()
