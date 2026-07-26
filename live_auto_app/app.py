import os
import queue
import subprocess
import threading
import tkinter as tk
from urllib.parse import urlsplit, urlunsplit
from pathlib import Path
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from license_core import has_activation, save_activation, validate_license_key


APP_TITLE = "直播录制切片助手"
DEFAULT_ROOT = r"G:\LiveAutoClipper"
BG = "#f4f7fb"
PANEL = "#ffffff"
TEXT = "#1f2937"
MUTED = "#667085"
PRIMARY = "#2563eb"
PRIMARY_DARK = "#1d4ed8"
SUCCESS = "#16a34a"
DANGER = "#dc2626"
WARNING = "#d97706"


class LiveAutoApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1040x760")
        self.minsize(960, 700)
        self.configure(bg=BG)
        self.command_queue = queue.Queue()
        self.current_process = None
        self.status_text = tk.StringVar(value="就绪")
        self.live_root = tk.StringVar(value=DEFAULT_ROOT)
        self.room_url = tk.StringVar(value="")
        self.clip_start = tk.StringVar(value="00:00:00")
        self.clip_end = tk.StringVar(value="00:01:00")
        self.merge_date = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.merge_keyword = tk.StringVar(value="")

        if not self.ensure_activated():
            self.destroy()
            return

        self.build_ui()
        self.after(200, self.drain_queue)

    def ensure_activated(self):
        if has_activation():
            return True
        dialog = ActivationDialog(self)
        self.wait_window(dialog)
        return dialog.activated

    def build_ui(self):
        self.setup_styles()

        root = ttk.Frame(self, padding=22, style="App.TFrame")
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root, style="App.TFrame")
        header.pack(fill=tk.X, pady=(0, 16))
        title_group = ttk.Frame(header, style="App.TFrame")
        title_group.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Label(title_group, text=APP_TITLE, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_group,
            text="录制直播、合并转写、按时间剪辑，一套流程完成。",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(4, 0))
        ttk.Button(header, text="打开程序目录", style="Soft.TButton", command=self.open_live_root).pack(
            side=tk.RIGHT
        )

        path_box = self.card(root, "程序目录")
        path_box.pack(fill=tk.X, pady=(0, 12))
        ttk.Entry(path_box, textvariable=self.live_root, style="App.TEntry").pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )
        ttk.Button(path_box, text="选择目录", style="Soft.TButton", command=self.pick_live_root).pack(
            side=tk.LEFT, padx=(10, 0)
        )

        room_box = self.card(root, "直播间")
        room_box.pack(fill=tk.X, pady=12)
        ttk.Entry(room_box, textvariable=self.room_url, style="App.TEntry").pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )
        ttk.Button(room_box, text="导入直播间", style="Soft.TButton", command=self.save_room_url).pack(
            side=tk.LEFT, padx=(10, 0)
        )

        actions = self.card(root, "常用操作")
        actions.pack(fill=tk.X, pady=10)
        for i in range(4):
            actions.columnconfigure(i, weight=1)

        ttk.Button(actions, text="开始录制", style="Primary.TButton", command=self.start_record).grid(
            row=0, column=0, sticky="ew", padx=(0, 8), pady=2, ipady=4
        )
        ttk.Button(
            actions,
            text="停止录制",
            style="Danger.TButton",
            command=lambda: self.run_script("stop_record.ps1"),
        ).grid(
            row=0, column=1, sticky="ew", padx=8, pady=2, ipady=4
        )
        ttk.Button(
            actions,
            text="完整转写",
            style="Soft.TButton",
            command=lambda: self.run_script("transcribe_latest.ps1"),
        ).grid(row=0, column=2, sticky="ew", padx=8, pady=2, ipady=4)
        ttk.Button(
            actions,
            text="分段转写",
            style="Soft.TButton",
            command=lambda: self.run_script("transcribe_latest_parts.ps1"),
        ).grid(row=0, column=3, sticky="ew", padx=(8, 0), pady=2, ipady=4)

        merge = self.card(root, "合并转写")
        merge.pack(fill=tk.X, pady=10)
        ttk.Label(merge, text="日期", style="Field.TLabel").pack(side=tk.LEFT)
        ttk.Entry(merge, textvariable=self.merge_date, width=14, style="App.TEntry").pack(
            side=tk.LEFT, padx=(8, 16)
        )
        ttk.Label(merge, text="主播关键词", style="Field.TLabel").pack(side=tk.LEFT)
        ttk.Entry(merge, textvariable=self.merge_keyword, width=28, style="App.TEntry").pack(
            side=tk.LEFT, padx=(8, 16)
        )
        ttk.Button(merge, text="合并并转写", style="Accent.TButton", command=self.merge_transcribe).pack(
            side=tk.LEFT
        )

        clip = self.card(root, "剪辑")
        clip.pack(fill=tk.X, pady=10)
        ttk.Label(clip, text="开始", style="Field.TLabel").pack(side=tk.LEFT)
        ttk.Entry(clip, textvariable=self.clip_start, width=14, style="App.TEntry").pack(
            side=tk.LEFT, padx=(8, 16)
        )
        ttk.Label(clip, text="结束", style="Field.TLabel").pack(side=tk.LEFT)
        ttk.Entry(clip, textvariable=self.clip_end, width=14, style="App.TEntry").pack(
            side=tk.LEFT, padx=(8, 16)
        )
        ttk.Button(clip, text="剪出片段", style="Accent.TButton", command=self.cut_clip).pack(side=tk.LEFT)
        ttk.Button(clip, text="打开 clips", style="Soft.TButton", command=lambda: self.open_subfolder("clips")).pack(
            side=tk.RIGHT
        )
        ttk.Button(
            clip,
            text="打开 transcripts",
            style="Soft.TButton",
            command=lambda: self.open_subfolder("transcripts"),
        ).pack(side=tk.RIGHT, padx=(0, 8))

        log_box = self.card(root, "运行日志")
        log_box.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        self.log = tk.Text(
            log_box,
            wrap=tk.WORD,
            height=18,
            font=("Consolas", 10),
            bg="#0f172a",
            fg="#e5e7eb",
            insertbackground="#e5e7eb",
            relief=tk.FLAT,
            padx=12,
            pady=10,
        )
        self.log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log.configure(yscrollcommand=scroll.set)

        status = ttk.Frame(root, style="App.TFrame")
        status.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(status, textvariable=self.status_text, style="Status.TLabel").pack(side=tk.LEFT)
        ttk.Label(status, text="输出目录：records / transcripts / clips", style="Hint.TLabel").pack(
            side=tk.RIGHT
        )

    def setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        default_font = ("Microsoft YaHei UI", 10)
        style.configure(".", font=default_font)
        style.configure("App.TFrame", background=BG)
        style.configure("Card.TLabelframe", background=PANEL, bordercolor="#d0d5dd", relief="solid")
        style.configure(
            "Card.TLabelframe.Label",
            background=BG,
            foreground=TEXT,
            font=("Microsoft YaHei UI", 11, "bold"),
        )
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Microsoft YaHei UI", 24, "bold"))
        style.configure("Subtitle.TLabel", background=BG, foreground=MUTED, font=("Microsoft YaHei UI", 10))
        style.configure("Field.TLabel", background=PANEL, foreground=TEXT)
        style.configure("Status.TLabel", background=BG, foreground=PRIMARY, font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Hint.TLabel", background=BG, foreground=MUTED)
        style.configure("App.TEntry", fieldbackground="#ffffff", bordercolor="#cbd5e1", lightcolor="#cbd5e1")
        self.button_style(style, "Primary.TButton", PRIMARY, "#ffffff", PRIMARY_DARK)
        self.button_style(style, "Danger.TButton", DANGER, "#ffffff", "#b91c1c")
        self.button_style(style, "Accent.TButton", SUCCESS, "#ffffff", "#15803d")
        self.button_style(style, "Soft.TButton", "#e8eefc", TEXT, "#dbe7ff")

    def button_style(self, style, name, bg, fg, active_bg):
        style.configure(name, background=bg, foreground=fg, borderwidth=0, focusthickness=0, padding=(14, 8))
        style.map(name, background=[("active", active_bg), ("pressed", active_bg)], foreground=[("disabled", "#98a2b3")])

    def card(self, parent, title):
        return ttk.LabelFrame(parent, text=title, padding=14, style="Card.TLabelframe")

    def scripts_dir(self):
        return Path(self.live_root.get()) / "scripts"

    def recorder_url_config(self):
        return Path(self.live_root.get()) / "DouyinLiveRecorder" / "config" / "URL_config.ini"

    def normalize_room_url(self, url):
        url = url.strip()
        if not url:
            return ""
        parsed = urlsplit(url)
        if parsed.netloc.endswith("douyin.com") and parsed.path.startswith("/"):
            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) >= 1:
                return urlunsplit((parsed.scheme, parsed.netloc, "/" + parts[0], "", ""))
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))

    def assert_script(self, name):
        script = self.scripts_dir() / name
        if not script.exists():
            raise FileNotFoundError(f"找不到脚本: {script}")
        return script

    def save_room_url(self):
        original_url = self.room_url.get().strip()
        url = self.normalize_room_url(original_url)
        if not url:
            messagebox.showwarning("直播间为空", "请先输入直播间链接。")
            return False
        if not (url.startswith("http://") or url.startswith("https://")):
            messagebox.showwarning("链接格式不正确", "直播间链接需要以 http:// 或 https:// 开头。")
            return False

        self.room_url.set(url)
        config = self.recorder_url_config()
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(url + "\n", encoding="utf-8")
        if original_url != url:
            self.append_log(f"已清洗直播间链接: {original_url}\n实际录制链接: {url}\n")
        self.append_log(f"已导入直播间: {url}\n写入配置: {config}\n")
        self.status_text.set("直播间已导入")
        return True

    def start_record(self):
        if not self.save_room_url():
            return
        self.append_log("准备启动录制：会先停止旧录制进程，再按当前直播间重新启动。\n")
        self.run_script("start_record.ps1")

    def run_script(self, name, args=None):
        try:
            script = self.assert_script(name)
        except Exception as exc:
            messagebox.showerror("错误", str(exc))
            return
        command = [
            "powershell",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ]
        if args:
            command.extend(args)
        self.run_command(command)

    def cut_clip(self):
        self.run_script(
            "cut_clip.ps1",
            ["-Start", self.clip_start.get().strip(), "-End", self.clip_end.get().strip()],
        )

    def merge_transcribe(self):
        date = self.merge_date.get().strip()
        keyword = self.merge_keyword.get().strip()
        if not date:
            messagebox.showwarning("日期为空", "请输入日期，例如 2026-06-29。")
            return
        args = ["-Date", date]
        if keyword:
            args.extend(["-Keyword", keyword])
        self.run_script("merge_transcribe_by_date.ps1", args)

    def run_command(self, command):
        if self.current_process and self.current_process.poll() is None:
            messagebox.showwarning("正在运行", "已有任务正在运行，请等它结束后再执行。")
            return
        self.status_text.set("任务运行中...")
        self.append_log("\n> " + " ".join(command) + "\n")
        thread = threading.Thread(target=self._worker, args=(command,), daemon=True)
        thread.start()

    def _worker(self, command):
        try:
            self.current_process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=self.live_root.get(),
            )
            for line in self.current_process.stdout:
                self.command_queue.put(line)
            code = self.current_process.wait()
            self.command_queue.put(f"\n任务结束，退出码: {code}\n")
            self.command_queue.put(("__STATUS__", "任务完成" if code == 0 else f"任务失败：退出码 {code}"))
        except Exception as exc:
            self.command_queue.put(f"\n运行失败: {exc}\n")
            self.command_queue.put(("__STATUS__", "运行失败"))
        finally:
            self.current_process = None

    def drain_queue(self):
        while True:
            try:
                line = self.command_queue.get_nowait()
            except queue.Empty:
                break
            if isinstance(line, tuple) and line[0] == "__STATUS__":
                self.status_text.set(line[1])
            else:
                self.append_log(line)
        self.after(200, self.drain_queue)

    def append_log(self, text):
        self.log.insert(tk.END, text)
        self.log.see(tk.END)

    def pick_live_root(self):
        chosen = filedialog.askdirectory(initialdir=self.live_root.get())
        if chosen:
            self.live_root.set(chosen)

    def open_live_root(self):
        path = Path(self.live_root.get())
        if path.exists():
            os.startfile(path)

    def open_subfolder(self, name):
        path = Path(self.live_root.get()) / name
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)


class ActivationDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("软件激活")
        self.geometry("600x250")
        self.resizable(False, False)
        self.activated = False
        self.license_key = tk.StringVar()
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.close)

        frame = ttk.Frame(self, padding=18)
        frame.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frame, text="请输入授权密钥", font=("Microsoft YaHei UI", 15, "bold")).pack(
            anchor="w"
        )
        ttk.Label(frame, text="每个密钥在本机只能激活一次。").pack(anchor="w", pady=(8, 12))

        ttk.Entry(frame, textvariable=self.license_key).pack(fill=tk.X, pady=(4, 16))

        buttons = ttk.Frame(frame)
        buttons.pack(fill=tk.X)
        ttk.Button(buttons, text="激活", command=self.activate).pack(side=tk.RIGHT)
        ttk.Button(buttons, text="退出", command=self.close).pack(side=tk.RIGHT, padx=(0, 8))

    def activate(self):
        key = self.license_key.get().strip()
        ok, message = validate_license_key(key)
        if not ok:
            messagebox.showerror("激活失败", message)
            return
        save_activation(key)
        self.activated = True
        messagebox.showinfo("激活成功", "授权已保存，可以开始使用。")
        self.destroy()

    def close(self):
        self.activated = False
        self.destroy()


if __name__ == "__main__":
    app = LiveAutoApp()
    app.mainloop()
