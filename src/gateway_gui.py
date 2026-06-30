"""
OpenClaw Gateway Tool - CustomTkinter Dark Red Theme
Service management GUI for OpenClaw gateway via Windows Scheduled Tasks
"""

import subprocess
import threading
import time
import sys
import os
import webbrowser
import socket
import ctypes
import atexit

import customtkinter as ctk
import pystray
from PIL import Image, ImageDraw

INSTANCE_PORT = 18790
_instance_lock = None


def _check_single_instance():
    global _instance_lock
    try:
        _instance_lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _instance_lock.bind(("127.0.0.1", INSTANCE_PORT))
        _instance_lock.listen(1)
        return True
    except socket.error:
        try:
            wake = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            wake.connect(("127.0.0.1", INSTANCE_PORT))
            wake.send(b"show")
            wake.close()
        except Exception:
            pass
        return False


if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

THEME_PATH = os.path.join(BASE_DIR, "dark-red.json")
if os.path.exists(THEME_PATH):
    ctk.set_default_color_theme(THEME_PATH)
else:
    ctk.set_default_color_theme("dark-blue")

ctk.set_appearance_mode("dark")


def _hide_console():
    try:
        wh = ctypes.windll.kernel32.GetConsoleWindow()
        if wh:
            ctypes.windll.user32.ShowWindow(wh, 0)
    except Exception:
        pass


def create_tray_icon_image(color="#b82020"):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, 60, 60], fill=color)
    draw.ellipse([22, 14, 32, 24], fill="white")
    draw.ellipse([32, 14, 42, 24], fill="white")
    draw.ellipse([14, 24, 24, 34], fill="white")
    draw.ellipse([40, 24, 50, 34], fill="white")
    draw.ellipse([22, 30, 42, 50], fill="white")
    return img


class GatewayManager:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("OpenClaw Gateway Tool")
        self.root.geometry("580x560")
        self.root.minsize(480, 460)
        self.root.resizable(True, True)

        self.log_file = None
        self._setup_log_file()
        atexit.register(self._close_log_file)

        self.tray_icon = None
        self.tray_icon_setup = False
        self._is_quitting = False
        self._last_status = None

        self.TASK_NAME = "OpenClaw Gateway"
        self.GATEWAY_PORT = 18789

        self._build_ui()
        self._start_instance_listener()
        self._try_elevate()
        self.check_status()
        self._start_status_polling()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_to_tray)

    def _try_elevate(self):
        try:
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
            if not is_admin:
                self.log("Non-admin mode. Service control may be limited.")
            else:
                self.log("Admin privileges")
        except Exception:
            pass

    def _setup_log_file(self):
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
        os.makedirs(log_dir, exist_ok=True)
        today = time.strftime("%Y-%m-%d")
        log_path = os.path.join(log_dir, f"gateway-{today}.log")
        self.log_file = open(log_path, "a", encoding="utf-8")
        self._cleanup_old_logs(log_dir, days=7)

    def _cleanup_old_logs(self, log_dir, days=7):
        cutoff = time.time() - days * 86400
        for fname in os.listdir(log_dir):
            fpath = os.path.join(log_dir, fname)
            if os.path.isfile(fpath) and fname.startswith("gateway-") and fname.endswith(".log"):
                try:
                    if os.path.getmtime(fpath) < cutoff:
                        os.remove(fpath)
                except Exception:
                    pass

    def _close_log_file(self):
        if self.log_file:
            try:
                self.log_file.close()
            except Exception:
                pass

    def log(self, msg):
        timestamp = time.strftime("%H:%M:%S")
        log_line = f"[{timestamp}] {msg}"
        try:
            self.log_area.configure(state="normal")
            self.log_area.insert("end", log_line + "\n")
            self.log_area.see("end")
            self.log_area.configure(state="disabled")
        except Exception:
            pass
        if self.log_file:
            try:
                full_ts = time.strftime("%Y-%m-%d %H:%M:%S")
                self.log_file.write(f"[{full_ts}] {msg}\n")
                self.log_file.flush()
            except Exception:
                pass

    def _start_instance_listener(self):
        def _listen():
            global _instance_lock
            while _instance_lock and not self._is_quitting:
                try:
                    _instance_lock.settimeout(1)
                    conn, _ = _instance_lock.accept()
                    data = conn.recv(4)
                    conn.close()
                    if data == b"show":
                        self.root.after(0, self._do_show_window)
                except (socket.timeout, OSError):
                    continue
                except Exception:
                    break
        threading.Thread(target=_listen, daemon=True).start()

    def _build_ui(self):
        header = ctk.CTkFrame(self.root, corner_radius=0, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 0))

        title = ctk.CTkLabel(header, text="OpenClaw Gateway Tool",
                             font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(side="left")

        self.status_dot = ctk.CTkLabel(header, text="Checking...", font=ctk.CTkFont(size=20))
        self.status_dot.pack(side="right", padx=(0, 6))
        self.status_text = ctk.CTkLabel(header, text="", font=ctk.CTkFont(size=14))
        self.status_text.pack(side="right")

        sep = ctk.CTkFrame(self.root, height=2, corner_radius=1)
        sep.pack(fill="x", padx=20, pady=(12, 8))

        btn_frame = ctk.CTkFrame(self.root)
        btn_frame.pack(fill="x", padx=20, pady=(0, 8))

        grid = ctk.CTkFrame(btn_frame, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(0, 12))

        buttons = [
            ("Start", self.start_gateway, True),
            ("Stop", self.stop_gateway, False),
            ("Restart", self.restart_gateway, False),
            ("Status", self.show_status, False),
            ("Browser", self.open_browser, False),
            ("Clear Log", self.clear_log, False),
        ]

        for i, (text, cmd, primary) in enumerate(buttons):
            row, col = divmod(i, 3)
            btn = ctk.CTkButton(
                grid, text=text, command=cmd,
                height=40, corner_radius=8,
                font=ctk.CTkFont(size=13, weight="bold" if primary else "normal"),
                fg_color=("#b82020", "#8b1515") if primary else None,
                hover_color=("#d42828", "#a01a1a") if primary else None,
            )
            btn.grid(row=row, column=col, padx=5, pady=5, sticky="ew")

        for col in range(3):
            grid.columnconfigure(col, weight=1)

        info_frame = ctk.CTkFrame(self.root)
        info_frame.pack(fill="x", padx=20, pady=(0, 8))

        info_inner = ctk.CTkFrame(info_frame, fg_color="transparent")
        info_inner.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(info_inner, text="http://127.0.0.1:18789",
                     font=ctk.CTkFont(family="Consolas", size=12)).pack(side="left")

        log_frame = ctk.CTkFrame(self.root)
        log_frame.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        log_label = ctk.CTkLabel(log_frame, text="Log Output",
                                 font=ctk.CTkFont(size=13, weight="bold"),
                                 anchor="w")
        log_label.pack(fill="x", padx=16, pady=(12, 6))

        self.log_area = ctk.CTkTextbox(
            log_frame, corner_radius=8,
            font=ctk.CTkFont(family="Consolas", size=12),
            state="disabled", wrap="word"
        )
        self.log_area.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _setup_tray(self):
        icon_image = create_tray_icon_image()
        menu = pystray.Menu(
            pystray.MenuItem("Show Window", self._tray_show_window, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Start", lambda: self.start_gateway()),
            pystray.MenuItem("Stop", lambda: self.stop_gateway()),
            pystray.MenuItem("Restart", lambda: self.restart_gateway()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._tray_quit),
        )
        self.tray_icon = pystray.Icon("OpenClaw Gateway", icon_image, "OpenClaw Gateway", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _on_close_to_tray(self):
        if not self.tray_icon_setup:
            self._setup_tray()
            self.tray_icon_setup = True
        self.root.withdraw()
        self.log("Minimized to system tray")

    def _tray_show_window(self, icon=None, item=None):
        self.root.after(0, self._do_show_window)

    def _do_show_window(self):
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass
            self.tray_icon = None
            self.tray_icon_setup = False
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _tray_quit(self, icon=None, item=None):
        self._is_quitting = True
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _run_schtasks(self, action, success_msg):
        def _run():
            try:
                self.log(f"Scheduled task: {action}...")
                if action == "end":
                    cmd = f'schtasks /End /TN "{self.TASK_NAME}"'
                elif action == "run":
                    cmd = f'schtasks /Run /TN "{self.TASK_NAME}"'
                elif action == "query":
                    cmd = f'schtasks /Query /TN "{self.TASK_NAME}" /FO LIST /V'
                else:
                    self.log(f"Unknown action: {action}")
                    return
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
                output = (result.stdout or '') + (result.stderr or '')
                for line in output.strip().split('\n'):
                    line = line.strip()
                    if line:
                        self.log(line)
                if result.returncode == 0:
                    self.log(success_msg)
                else:
                    self.log(f'Operation failed (code: {result.returncode})')
            except subprocess.TimeoutExpired:
                self.log("Operation timed out")
            except Exception as e:
                self.log(f"Error: {e}")
            finally:
                self.root.after(1500, self.check_status)
        threading.Thread(target=_run, daemon=True).start()

    def check_status(self):
        def _check():
            port_open = False
            http_ok = False
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(2)
                port_open = s.connect_ex(("127.0.0.1", self.GATEWAY_PORT)) == 0
                s.close()
            except Exception:
                pass
            if port_open:
                try:
                    s2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s2.settimeout(3)
                    s2.connect(("127.0.0.1", self.GATEWAY_PORT))
                    s2.send(b"GET /healthz HTTP/1.0\r\n\r\n")
                    resp = s2.recv(256)
                    http_ok = b"200" in resp or b"OK" in resp
                    s2.close()
                except Exception:
                    http_ok = port_open
            if http_ok:
                text = "Running"
                dot = "green"
            elif port_open:
                text = "Port responding, HTTP degraded"
                dot = "yellow"
            else:
                text = "Stopped"
                dot = "red"
            self.root.after(0, lambda t=text, d=dot: (
                self.status_text.configure(text=t),
                self.status_dot.configure(text=d)
            ))
        threading.Thread(target=_check, daemon=True).start()

    def _start_status_polling(self):
        self.check_status()
        self.root.after(5000, self._start_status_polling)

    def start_gateway(self):
        self._run_schtasks("run", "Scheduled task triggered")

    def stop_gateway(self):
        def _run():
            self.log("Stopping gateway...")
            subprocess.run(f'schtasks /End /TN "{self.TASK_NAME}"', shell=True, capture_output=True, timeout=10)
            time.sleep(1)
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(3)
                s.connect(("127.0.0.1", self.GATEWAY_PORT))
                s.send(b"POST /__openclaw__/shutdown HTTP/1.0\r\n\r\n")
                s.close()
                self.log("Shutdown signal sent")
            except Exception:
                pass
            self.root.after(1500, self.check_status)
        threading.Thread(target=_run, daemon=True).start()

    def restart_gateway(self):
        def _run():
            self.log("Restarting service...")
            self.log("  [1/4] Stopping scheduled task...")
            subprocess.run(f'schtasks /End /TN "{self.TASK_NAME}"', shell=True, capture_output=True, timeout=10)
            time.sleep(2)
            self.log("  [2/4] Sending shutdown signal...")
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(3)
                s.connect(("127.0.0.1", self.GATEWAY_PORT))
                s.send(b"POST /__openclaw__/shutdown HTTP/1.0\r\n\r\n")
                s.close()
            except Exception:
                pass
            time.sleep(2)
            self.log("  [3/4] Starting gateway...")
            result = subprocess.run(f'schtasks /Run /TN "{self.TASK_NAME}"', shell=True, capture_output=True, text=True, timeout=15)
            if result.returncode == 0:
                self.log("Gateway restarted successfully")
            else:
                self.log(f"Restart failed (code: {result.returncode})")
            self.root.after(2000, self.check_status)
        threading.Thread(target=_run, daemon=True).start()

    def show_status(self):
        self._run_schtasks("query", "Status query completed")

    def open_browser(self):
        webbrowser.open("http://127.0.0.1:18789")
        self.log("Browser opened")

    def clear_log(self):
        try:
            self.log_area.configure(state="normal")
            self.log_area.delete("1.0", "end")
            self.log_area.configure(state="disabled")
        except Exception:
            pass

    def run(self):
        self.root.mainloop()
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception:
                pass


if __name__ == "__main__":
    _hide_console()
    if not _check_single_instance():
        sys.exit(0)
    app = GatewayManager()
    app.run()
