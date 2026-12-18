"""Giao diện Tkinter: cửa sổ đăng nhập và cửa sổ điều khiển bot."""
import logging
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import requests

from . import auth
from . import config as C
from .bot import BotController, Settings
from .detectors import missing_templates

log = logging.getLogger(__name__)
MAX_LOG_LINES = 2000


class _QueueHandler(logging.Handler):
    def __init__(self, q):
        super().__init__()
        self.q = q

    def emit(self, record):
        self.q.put(self.format(record))


# ====================================================================== LOGIN
def login_window():
    """Hiện cửa sổ đăng nhập. Trả về (username, device_id) hoặc None nếu đóng cửa sổ."""
    root = tk.Tk()
    root.title("Đăng Nhập Bot")
    root.resizable(False, False)
    w, h = 350, 250
    root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 2}")

    tk.Label(root, text="ĐĂNG NHẬP HỆ THỐNG", font=("Arial", 14, "bold")).pack(pady=20)
    form = tk.Frame(root)
    form.pack()
    tk.Label(form, text="Tài khoản:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
    e_user = tk.Entry(form, width=25)
    e_user.grid(row=0, column=1, padx=5, pady=5)
    tk.Label(form, text="Mật khẩu:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
    e_pass = tk.Entry(form, show="*", width=25)
    e_pass.grid(row=1, column=1, padx=5, pady=5)

    state = {"result": None}
    results = queue.Queue()
    device_id = auth.get_device_id()

    btn = tk.Button(root, text="Đăng Nhập", font=("Arial", 10, "bold"), bg="#000000", fg="white", width=15)
    btn.pack(pady=20)

    def worker(user, pwd):  # chạy ở thread phụ để UI không bị treo
        try:
            results.put(auth.login(user, pwd, device_id) + (user,))
        except requests.exceptions.RequestException:
            results.put((None, "Không thể kết nối đến server. Vui lòng kiểm tra lại mạng hoặc server!", user))

    def poll():
        try:
            ok, msg, user = results.get_nowait()
        except queue.Empty:
            root.after(100, poll)
            return
        btn.config(state="normal")
        if ok:
            state["result"] = (user, device_id)
            root.destroy()
        else:
            messagebox.showerror("Thất bại" if ok is False else "Lỗi Kết Nối", msg)

    def attempt(_event=None):
        user, pwd = e_user.get(), e_pass.get()
        if not user or not pwd:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập đầy đủ tài khoản và mật khẩu!")
            return
        btn.config(state="disabled")
        threading.Thread(target=worker, args=(user, pwd), daemon=True).start()
        poll()

    btn.config(command=attempt)
    root.bind("<Return>", attempt)
    root.mainloop()
    return state["result"]


# ======================================================================== APP
class App:
    BASE_W, BASE_H = 600, 650

    def __init__(self, username=None, device_id=None):
        self.bot = BotController()
        self.overlay = None
        self._resize_job = None
        self._scale = 1.0
        self._guard = None

        self.root = tk.Tk()
        self.root.title("💎 ROK GEM FARM BOT")
        self.root.geometry(f"{self.BASE_W}x{self.BASE_H}")
        self.root.minsize(500, 520)
        self.root.tk.call("tk", "scaling", 1.0)
        self.root.option_add("*Font", ("Consolas", 12))
        self.root.bind("<Configure>", self._on_resize)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self._build()
        self._setup_logging()

        if username and device_id:
            self._guard = auth.SessionGuard(username, device_id,
                                            lambda: self._events.put("kicked"))
            self._guard.start()
        self._poll()

        missing = missing_templates()
        if missing:
            log.error("Thiếu %d file ảnh: %s", len(missing), ", ".join(missing))

    # ------------------------------------------------------------------ UI
    def _build(self):
        style = ttk.Style(self.root)
        style.configure("Big.TButton", font=("Consolas", 14, "bold"), padding=(24, 16))
        style.configure("TLabelframe.Label", font=("Consolas", 13, "bold"))
        style.configure("TLabel", font=("Consolas", 12))

        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="💎 Đào Gem ", font=("Consolas", 18, "bold"), anchor="center").pack(pady=(5, 12))
        ttk.Label(main, text=f"Vùng game: {C.GAME_W} x {C.GAME_H}", anchor="center").pack(pady=(0, 12))

        self.v_dao = tk.StringVar(value="5")
        self.v_move = tk.StringVar(value=str(C.DEFAULT_MOVE_TIME))
        self.v_timeout = tk.StringVar(value=str(int(C.DEFAULT_TIMEOUT)))
        self.v_region = tk.BooleanVar(value=True)

        cfg = ttk.LabelFrame(main, text="⚙ Cấu hình", padding=12)
        cfg.pack(fill="x", pady=8)
        rows = [("Số đạo farm (1–7):", self.v_dao),
                ("Thời gian di chuyển map (s):", self.v_move),
                ("Thời gian 1 đạo tìm gem (s):", self.v_timeout)]
        for r, (label, var) in enumerate(rows):
            ttk.Label(cfg, text=label).grid(row=r, column=0, sticky="w", padx=6, pady=6)
            ttk.Entry(cfg, width=8, textvariable=var, font=("Consolas", 13)).grid(row=r, column=1, padx=6, pady=6)
        ttk.Label(cfg, text="Bật đi farm khu vực (Farm Region):").grid(row=3, column=0, sticky="w", padx=6, pady=6)
        ttk.Checkbutton(cfg, variable=self.v_region, text="Bật / Tắt").grid(row=3, column=1, sticky="w", padx=6, pady=6)
        cfg.columnconfigure(2, weight=1)

        self.coord_frame = ttk.LabelFrame(main, text="📍 Tọa độ Vùng Farm", padding=12)
        self.coord_frame.pack(fill="x", pady=8)
        self.x_vars, self.y_vars = [], []
        for i in range(C.MAX_DAO):
            r, c = i // 2, (i % 2) * 4
            ttk.Label(self.coord_frame, text=f"Đạo {i + 1} : X =").grid(row=r, column=c, sticky="e", padx=(10, 2), pady=4)
            xv, yv = tk.StringVar(value="0"), tk.StringVar(value="0")
            ttk.Entry(self.coord_frame, width=5, textvariable=xv, font=("Consolas", 11)).grid(row=r, column=c + 1, padx=2, pady=4)
            ttk.Label(self.coord_frame, text="Y =").grid(row=r, column=c + 2, sticky="e", padx=(5, 2), pady=4)
            ttk.Entry(self.coord_frame, width=5, textvariable=yv, font=("Consolas", 11)).grid(row=r, column=c + 3, sticky="w", padx=2, pady=4)
            self.x_vars.append(xv)
            self.y_vars.append(yv)
        ttk.Button(self.coord_frame, text="⚡ Điền nhanh (từ Đạo 1, trừ 50)",
                   command=self._auto_fill).grid(row=4, column=0, columnspan=8, pady=(10, 0))

        self.btn_frame = ttk.Frame(main)
        self.btn_frame.pack(fill="x", pady=12)
        for col, (text, cmd) in enumerate([("▶ Start / Resume", self._start),
                                           ("⏸ Pause", self.bot.pause),
                                           ("⛔ Stop", self.bot.stop)]):
            ttk.Button(self.btn_frame, text=text, command=cmd, style="Big.TButton").grid(row=0, column=col, padx=6, sticky="nsew")
        self.btn_frame.columnconfigure((0, 1, 2), weight=1)

        ov = ttk.Frame(main)
        ov.pack(fill="x", pady=8)
        ttk.Button(ov, text="🟩 Hiện vùng game", command=self._show_overlay, style="Big.TButton").grid(row=0, column=0, padx=6, sticky="nsew")
        ttk.Button(ov, text="❌ Tắt vùng game", command=self._hide_overlay, style="Big.TButton").grid(row=0, column=1, padx=6, sticky="nsew")
        ov.columnconfigure((0, 1), weight=1)

        lf = ttk.LabelFrame(main, text="📜 Log bot", padding=8)
        lf.pack(fill="both", expand=True, pady=(12, 0))
        self.log_text = tk.Text(lf, bg="black", fg="lime", state="disabled", wrap="word", font=("Consolas", 11))
        self.log_text.pack(fill="both", expand=True)

        self.v_region.trace_add("write", self._toggle_coords)

    def _toggle_coords(self, *_):
        if self.v_region.get():
            self.coord_frame.pack(fill="x", pady=8, before=self.btn_frame)
        else:
            self.coord_frame.pack_forget()

    def _auto_fill(self):
        try:
            bx, by = int(self.x_vars[0].get()), int(self.y_vars[0].get())
        except ValueError:
            log.error("Vui lòng nhập tọa độ hợp lệ cho Đạo 1 trước khi bấm điền nhanh.")
            return
        for i in range(1, C.MAX_DAO):
            self.x_vars[i].set(str(bx - i * 50))
            self.y_vars[i].set(str(by - i * 50))
        log.info("✅ Đã điền nhanh tọa độ cho các đạo còn lại!")

    # --------------------------------------------------------------- bot
    def _start(self):
        if self.bot.running:
            self.bot.start(self.bot.settings)  # resume (hoặc báo đang dừng)
            return
        try:
            n = int(self.v_dao.get())
            coords = {}
            for i in range(n):
                try:
                    coords[i + 1] = (int(self.x_vars[i].get()), int(self.y_vars[i].get()))
                except ValueError:
                    log.warning("Lỗi đọc tọa độ đạo %d, dùng mặc định (0,0)", i + 1)
                    coords[i + 1] = (0, 0)
            settings = Settings.parse(n, self.v_move.get(), self.v_timeout.get(), self.v_region.get(), coords)
        except (ValueError, IndexError):
            log.error("❌ Số đạo không hợp lệ")
            return
        self.bot.start(settings)

    # ----------------------------------------------------------- overlay
    def _show_overlay(self):
        if self.overlay and self.overlay.winfo_exists():
            return
        ov = self.overlay = tk.Toplevel(self.root)
        ov.overrideredirect(True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.35)
        ov.attributes("-transparentcolor", "black")
        ov.geometry(f"{C.GAME_W}x{C.GAME_H}+0+0")
        cv = tk.Canvas(ov, width=C.GAME_W, height=C.GAME_H, bg="black", highlightthickness=0)
        cv.pack()
        cv.create_rectangle(4, 4, C.GAME_W - 2, C.GAME_H - 2, outline="#FFFF00", width=15)
        ov.bind("<Escape>", lambda e: self._hide_overlay())

    def _hide_overlay(self):
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy()
        self.overlay = None

    # ---------------------------------------------------- scale / resize
    def _on_resize(self, event):
        if event.widget is not self.root:
            return
        if self._resize_job:
            self.root.after_cancel(self._resize_job)
        w, h = event.width, event.height

        def apply():
            scale = max(0.8, min(min(w / self.BASE_W, h / self.BASE_H), 1.6))
            if scale != self._scale:
                self._scale = scale
                self.root.tk.call("tk", "scaling", scale)
        self._resize_job = self.root.after(120, apply)

    # --------------------------------------------------------------- log
    def _setup_logging(self):
        self._log_q = queue.Queue()
        self._events = queue.Queue()
        h = _QueueHandler(self._log_q)
        h.setFormatter(logging.Formatter("%(message)s\n"))
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        root_logger.addHandler(h)

    def _poll(self):
        t = self.log_text
        lines = []
        while True:
            try:
                lines.append(self._log_q.get_nowait())
            except queue.Empty:
                break
        if lines:
            t.configure(state="normal")
            t.insert("end", "".join(lines))
            extra = int(t.index("end-1c").split(".")[0]) - MAX_LOG_LINES
            if extra > 0:
                t.delete("1.0", f"{extra + 1}.0")
            t.see("end")
            t.configure(state="disabled")
        try:
            if self._events.get_nowait() == "kicked":
                self.bot.stop()
                messagebox.showerror("Bị Đăng Xuất",
                                     "Tài khoản của bạn đã được đăng nhập từ một thiết bị khác! Bot sẽ tự đóng.")
                self._close()
                return
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _close(self):
        self.bot.stop()
        if self._guard:
            self._guard.halt()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
