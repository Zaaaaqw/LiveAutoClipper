import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import winreg
import zipfile
from ctypes import wintypes
from pathlib import Path
from tkinter import BooleanVar, StringVar, Tk, filedialog, messagebox
from tkinter import ttk


APP_NAME = "直播录制切片助手"
APP_VERSION = "2.4.0"
PUBLISHER = "LiveAutoClipper"
MAIN_EXE = "直播录制切片助手_web.exe"
PAYLOAD_NAME = "LiveAutoClipper_2.4.0.zip"
UNINSTALL_EXE = "卸载直播录制切片助手.exe"
REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\LiveAutoClipper"
PRESERVE_DIRS = {"records", "transcripts", "clips", "merged", "subtitled", "logs"}
PRESERVE_FILES = {
    "config/streamers.json",
    "DouyinLiveRecorder/config/URL_config.ini",
    "DouyinLiveRecorder/config/config.ini",
    "latest_video.txt",
    "recording_session_start.txt",
}


def resource_path(relative):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def default_install_dir():
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    return base / "Programs" / "LiveAutoClipper"


def powershell_quote(value):
    return str(value).replace("'", "''")


def run_hidden(command):
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(command, check=False, creationflags=creation_flags)


def close_running_installed_app(target):
    """Close only the running main executable from this exact install path."""
    main_exe = (Path(target) / MAIN_EXE).resolve()
    if not main_exe.exists():
        return

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot_flag = 0x00000002
    query_access = 0x1000
    terminate_access = 0x0001
    invalid_handle = ctypes.c_void_p(-1).value

    class ProcessEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(ProcessEntry32),
    ]
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(ProcessEntry32),
    ]
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateProcess.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    snapshot = kernel32.CreateToolhelp32Snapshot(snapshot_flag, 0)
    if snapshot == invalid_handle:
        raise PermissionError("进程检测失败，请退出旧版软件后重试。")

    target_path = os.path.normcase(str(main_exe))
    entry = ProcessEntry32()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        has_entry = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while has_entry:
            if entry.szExeFile.casefold() == MAIN_EXE.casefold():
                process = kernel32.OpenProcess(
                    query_access | terminate_access, False, entry.th32ProcessID
                )
                if process:
                    try:
                        size = wintypes.DWORD(32768)
                        buffer = ctypes.create_unicode_buffer(size.value)
                        if kernel32.QueryFullProcessImageNameW(
                            process, 0, buffer, ctypes.byref(size)
                        ):
                            running_path = os.path.normcase(
                                str(Path(buffer.value).resolve())
                            )
                            if running_path == target_path:
                                if not kernel32.TerminateProcess(process, 0):
                                    raise PermissionError(
                                        "旧版软件仍在运行，请退出软件后重试。"
                                    )
                                kernel32.WaitForSingleObject(process, 5000)
                    finally:
                        kernel32.CloseHandle(process)
            has_entry = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)

    for _ in range(30):
        try:
            with main_exe.open("r+b"):
                return
        except PermissionError:
            time.sleep(0.2)
    raise PermissionError("旧版主程序仍被占用，请在任务管理器中结束软件后重试。")


def shortcut_paths():
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{APP_NAME}.lnk"
    start_menu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk"
    return desktop, start_menu


def create_shortcut(shortcut, target, working_dir):
    shortcut.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "$ws=New-Object -ComObject WScript.Shell;"
        f"$s=$ws.CreateShortcut('{powershell_quote(shortcut)}');"
        f"$s.TargetPath='{powershell_quote(target)}';"
        f"$s.WorkingDirectory='{powershell_quote(working_dir)}';"
        f"$s.IconLocation='{powershell_quote(target)},0';"
        "$s.Save()"
    )
    run_hidden(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script])


def register_uninstaller(install_dir):
    uninstall = install_dir / UNINSTALL_EXE
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(install_dir / MAIN_EXE))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'"{uninstall}" "{install_dir}"')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def remove_registration():
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY)
    except FileNotFoundError:
        pass


def normalized_member_name(name):
    parts = [part for part in name.replace("\\", "/").split("/") if part]
    if parts and parts[0].lower() == "liveautoclipper":
        parts = parts[1:]
    if any(part in {".", ".."} for part in parts):
        raise ValueError("安装包包含无效路径")
    return "/".join(parts)


def should_preserve(relative, destination):
    top = relative.split("/", 1)[0].lower()
    if top in PRESERVE_DIRS:
        return True
    return destination.exists() and relative in PRESERVE_FILES


def extract_bundle(bundle, target, progress=None):
    with zipfile.ZipFile(bundle) as archive:
        files = [item for item in archive.infolist() if not item.is_dir()]
        total = max(1, sum(item.file_size for item in files))
        completed = 0
        for item in files:
            relative = normalized_member_name(item.filename)
            if not relative:
                continue
            destination = target / Path(relative)
            resolved = destination.resolve()
            if os.path.commonpath([str(target), str(resolved)]) != str(target):
                raise ValueError("安装包路径校验失败")
            if not should_preserve(relative, destination):
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, destination.open("wb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
            completed += item.file_size
            if progress:
                progress(3 + completed * 87 / total, f"正在安装：{Path(relative).name}")


class Installer:
    def __init__(self):
        self.root = Tk()
        self.root.title(f"{APP_NAME} 安装程序")
        self.root.geometry("680x430")
        self.root.minsize(620, 410)
        self.install_dir = StringVar(value=str(default_install_dir()))
        self.desktop_shortcut = BooleanVar(value=True)
        self.start_shortcut = BooleanVar(value=True)
        self.launch_after = BooleanVar(value=True)
        self.status = StringVar(value="准备安装")
        self.progress = StringVar(value="0%")
        self.installing = False
        self.build_ui()

    def build_ui(self):
        frame = ttk.Frame(self.root, padding=28)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=APP_NAME, font=("Microsoft YaHei UI", 21, "bold")).pack(anchor="w")
        ttk.Label(frame, text=f"版本 {APP_VERSION} · 本机安装向导", foreground="#64748b").pack(anchor="w", pady=(3, 24))

        ttk.Label(frame, text="安装位置").pack(anchor="w")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(7, 16))
        ttk.Entry(row, textvariable=self.install_dir).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="浏览", command=self.browse).pack(side="left", padx=(8, 0))

        ttk.Checkbutton(frame, text="创建桌面快捷方式", variable=self.desktop_shortcut).pack(anchor="w", pady=3)
        ttk.Checkbutton(frame, text="创建开始菜单快捷方式", variable=self.start_shortcut).pack(anchor="w", pady=3)
        ttk.Checkbutton(frame, text="安装完成后启动软件", variable=self.launch_after).pack(anchor="w", pady=3)

        ttk.Separator(frame).pack(fill="x", pady=18)
        status_row = ttk.Frame(frame)
        status_row.pack(fill="x")
        ttk.Label(status_row, textvariable=self.status).pack(side="left")
        ttk.Label(status_row, textvariable=self.progress).pack(side="right")
        self.bar = ttk.Progressbar(frame, maximum=100)
        self.bar.pack(fill="x", pady=(8, 20))

        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        self.install_button = ttk.Button(actions, text="开始安装", command=self.start_install)
        self.install_button.pack(side="right")
        ttk.Button(actions, text="退出", command=self.root.destroy).pack(side="right", padx=(0, 8))
        ttk.Label(
            frame,
            text="程序默认安装在当前用户目录，不需要管理员权限。首次启动会继续安装录制与转写依赖。",
            foreground="#64748b",
            wraplength=610,
        ).pack(anchor="w", pady=(22, 0))

    def browse(self):
        selected = filedialog.askdirectory(initialdir=self.install_dir.get())
        if selected:
            self.install_dir.set(str(Path(selected) / "LiveAutoClipper") if Path(selected).name.lower() != "liveautoclipper" else selected)

    def start_install(self):
        if self.installing:
            return
        self.installing = True
        self.install_button.configure(state="disabled")
        threading.Thread(target=self.install, daemon=True).start()

    def set_progress(self, value, text):
        self.root.after(0, lambda: self.bar.configure(value=value))
        self.root.after(0, lambda: self.progress.set(f"{int(value)}%"))
        self.root.after(0, lambda: self.status.set(text))

    def install(self):
        try:
            target = Path(self.install_dir.get()).expanduser().resolve()
            target.mkdir(parents=True, exist_ok=True)
            probe = target / f".write-test-{uuid.uuid4().hex}"
            probe.write_text("ok", encoding="ascii")
            probe.unlink()

            bundle = resource_path(f"assets/{PAYLOAD_NAME}")
            if not bundle.exists():
                raise FileNotFoundError("安装数据包缺失")

            self.set_progress(1, "正在关闭运行中的旧版本")
            close_running_installed_app(target)
            self.set_progress(2, "正在检查安装包")
            extract_bundle(bundle, target, self.set_progress)

            main_exe = target / MAIN_EXE
            if not main_exe.exists():
                raise FileNotFoundError("主程序安装失败")

            self.set_progress(92, "正在创建卸载入口")
            if not (target / UNINSTALL_EXE).exists():
                raise FileNotFoundError("卸载程序安装失败")
            register_uninstaller(target)

            desktop, start_menu = shortcut_paths()
            if self.desktop_shortcut.get():
                create_shortcut(desktop, main_exe, target)
            if self.start_shortcut.get():
                create_shortcut(start_menu, main_exe, target)

            self.set_progress(100, "安装完成")
            self.root.after(0, lambda: messagebox.showinfo(APP_NAME, f"安装完成：\n{target}"))
            if self.launch_after.get():
                subprocess.Popen([str(main_exe)], cwd=str(target))
            self.root.after(0, self.root.destroy)
        except Exception as exc:
            self.root.after(0, lambda exc=exc: messagebox.showerror("安装失败", f"{exc}\n\n已下载或已安装的文件会保留，重新运行安装程序即可继续。"))
            self.root.after(0, lambda: self.install_button.configure(state="normal"))
            self.root.after(0, lambda: self.status.set("安装失败，可以重试"))
            self.installing = False

    def run(self):
        self.root.mainloop()


def remove_local_app_data():
    """删除 %APPDATA% 与 %LOCALAPPDATA% 下的授权、加密凭据与下载缓存。"""
    for base_env in ("APPDATA", "LOCALAPPDATA"):
        base = os.environ.get(base_env)
        if not base:
            continue
        data_dir = Path(base) / "LiveAutoClipper"
        if data_dir.exists():
            shutil.rmtree(data_dir, ignore_errors=True)


def uninstall(install_dir):
    root = Tk()
    root.withdraw()
    target = Path(install_dir).resolve()
    confirmed = messagebox.askyesno(
        "卸载直播录制切片助手",
        "确定卸载程序和运行环境吗？\n\n录制视频、文稿、剪辑和日志将保留在原目录。",
    )
    if not confirmed:
        return
    remove_data = messagebox.askyesno(
        "卸载直播录制切片助手",
        "是否同时删除本机保存的授权记录、加密凭据和下载缓存？\n\n"
        "选择“否”将保留这些数据，重新安装后可以继续使用。",
        default=messagebox.NO,
    )
    remove_registration()
    if remove_data:
        remove_local_app_data()
    for shortcut in shortcut_paths():
        shortcut.unlink(missing_ok=True)
    for child in list(target.iterdir()):
        if child.name.lower() in PRESERVE_DIRS:
            continue
        if child.name == UNINSTALL_EXE:
            continue
        try:
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        except OSError:
            pass
    messagebox.showinfo("卸载完成", f"程序已卸载。用户数据保留在：\n{target}")
    uninstaller = target / UNINSTALL_EXE
    command = f'ping 127.0.0.1 -n 3 > nul & del /f /q "{uninstaller}"'
    subprocess.Popen(["cmd", "/c", command], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--close-running-test":
        close_running_installed_app(Path(sys.argv[2]).resolve())
        return
    if len(sys.argv) >= 2 and sys.argv[1] == "--self-test":
        with tempfile.TemporaryDirectory(prefix="LiveAutoClipper-setup-test-") as temporary:
            target = Path(temporary).resolve()
            extract_bundle(resource_path(f"assets/{PAYLOAD_NAME}"), target)
            required = [
                target / MAIN_EXE,
                target / UNINSTALL_EXE,
                target / "runtime" / "python" / "python.exe",
                target / "tools" / "ffmpeg" / "ffmpeg.exe",
                target / "tools" / "ffmpeg" / "ffprobe.exe",
                target / "tools" / "node" / "node.exe",
                target / "scripts" / "start_record.ps1",
                target / "scripts" / "setup_environment.ps1",
                target / "scripts" / "burn_subtitles.ps1",
                target / "_internal" / "pythonnet" / "runtime" / "Python.Runtime.dll",
            ]
            if not all(path.exists() and path.stat().st_size > 0 for path in required):
                raise RuntimeError("Installer self-test failed")
            result = run_hidden([str(target / MAIN_EXE), "--self-test"])
            if result.returncode != 0:
                raise RuntimeError(f"Application self-test failed: {result.returncode}")
            setup_result = run_hidden(
                [
                    "powershell",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(target / "scripts" / "setup_environment.ps1"),
                    "-ValidateOnly",
                ]
            )
            if setup_result.returncode != 0:
                raise RuntimeError(
                    f"Bundled runtime validation failed: {setup_result.returncode}"
                )
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--uninstall":
        uninstall(sys.argv[2])
        return
    Installer().run()


if __name__ == "__main__":
    main()
