import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path
from tkinter import Tk, messagebox


APP_NAME = "直播录制切片助手"
UNINSTALL_EXE = "卸载直播录制切片助手.exe"
REGISTRY_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\LiveAutoClipper"
PRESERVE_DIRS = {"records", "transcripts", "clips", "merged", "logs"}


def shortcut_paths():
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{APP_NAME}.lnk"
    start_menu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk"
    return desktop, start_menu


def remove_registration():
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY)
    except FileNotFoundError:
        pass


def remove_local_app_data():
    """删除 %APPDATA% 与 %LOCALAPPDATA% 下的授权、加密凭据与下载缓存。"""
    for base_env in ("APPDATA", "LOCALAPPDATA"):
        base = os.environ.get(base_env)
        if not base:
            continue
        data_dir = Path(base) / "LiveAutoClipper"
        if data_dir.exists():
            shutil.rmtree(data_dir, ignore_errors=True)


def uninstall(target):
    root = Tk()
    root.withdraw()
    confirmed = messagebox.askyesno(
        f"卸载{APP_NAME}",
        "确定卸载程序和运行环境吗？\n\n录制视频、文稿、剪辑和日志将保留在原目录。",
    )
    if not confirmed:
        return
    remove_data = messagebox.askyesno(
        f"卸载{APP_NAME}",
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
        if child.name.lower() in PRESERVE_DIRS or child.name == UNINSTALL_EXE:
            continue
        try:
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        except OSError:
            pass
    messagebox.showinfo("卸载完成", f"程序已卸载。用户数据保留在：\n{target}")
    command = f'ping 127.0.0.1 -n 3 > nul & del /f /q "{target / UNINSTALL_EXE}"'
    subprocess.Popen(["cmd", "/c", command], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(sys.executable).resolve().parent
    uninstall(target)


if __name__ == "__main__":
    main()
