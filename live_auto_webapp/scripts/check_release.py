# -*- coding: utf-8 -*-
"""发布包脱敏与完整性校验。

打包发布前运行，防止把凭据、激活记录或个人数据带进发布包：

    python scripts\check_release.py [发布目录]

默认检查 work\release_2.2\LiveAutoClipper。任何一项不通过都会以退出码 1 结束，
并列出全部问题；打包流水线应在校验失败时终止。
"""
import re
import sys
from pathlib import Path


# 与 app.py 中 CREDENTIAL_FIELD_PATTERN 保持一致
CREDENTIAL_FIELD_PATTERN = re.compile(
    r"cookie|token|account|password|passwd|username|authorization|账号|密码|授权码",
    re.IGNORECASE,
)

# 无论出现在发布目录哪里都不允许携带的文件
FORBIDDEN_FILES = {
    "credentials.dat",
    "activation.json",
    "used_keys.json",
    "latest_video.txt",
    "recording_session_start.txt",
    "cookies.txt",
}

# 属于用户本机产物、发布包中必须为空的目录
USER_DATA_DIRS = {"records", "transcripts", "clips", "merged", "subtitled", "logs"}

# 发布包缺少其中任一项，首次安装或录制启动必然失败。
REQUIRED_RUNTIME_FILES = {
    "runtime/python/python.exe",
    "tools/ffmpeg/ffmpeg.exe",
    "tools/ffmpeg/ffprobe.exe",
    "tools/node/node.exe",
    "scripts/setup_environment.ps1",
    "scripts/start_record.ps1",
    "scripts/burn_subtitles.ps1",
    "DouyinLiveRecorder/main.py",
    "DouyinLiveRecorder/src/__init__.py",
    "DouyinLiveRecorder/ffmpeg_install.py",
}


def iter_config_credentials(config_path):
    """返回 config.ini 中已填写内容的凭据字段名。"""
    filled = []
    for line in config_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "=" not in line or line.lstrip().startswith(("#", ";")):
            continue
        key, value = line.split("=", 1)
        if CREDENTIAL_FIELD_PATTERN.search(key) and value.strip():
            filled.append(key.strip())
    return filled


def read_declared_version(path, pattern=r'APP_VERSION\s*=\s*"([^"]+)"'):
    match = re.search(pattern, path.read_text(encoding="utf-8", errors="ignore"))
    return match.group(1) if match else ""


def check_release_dir(release_dir):
    """校验发布目录，返回问题列表；为空表示通过。"""
    release_dir = Path(release_dir)
    problems = []
    if not release_dir.is_dir():
        return [f"发布目录不存在：{release_dir}"]

    for relative in sorted(REQUIRED_RUNTIME_FILES):
        path = release_dir / Path(relative)
        if not path.is_file() or path.stat().st_size == 0:
            problems.append(f"缺少或为空的运行文件：{relative}")

    config_path = release_dir / "DouyinLiveRecorder" / "config" / "config.ini"
    if config_path.exists():
        for field in iter_config_credentials(config_path):
            problems.append(f"config.ini 中凭据字段仍有内容：{field}")
    else:
        problems.append(f"缺少录制器配置模板：{config_path}")

    url_config = release_dir / "DouyinLiveRecorder" / "config" / "URL_config.ini"
    if url_config.exists():
        content = [
            line
            for line in url_config.read_text(encoding="utf-8", errors="ignore").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        if content:
            problems.append("URL_config.ini 携带了直播间地址（属于个人数据），发布前应清空。")

    start_script = release_dir / "scripts" / "start_record.ps1"
    if start_script.exists():
        raw = start_script.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            problems.append("start_record.ps1 必须使用 UTF-8 BOM，避免 Windows PowerShell 中文解析失败。")
        text = raw.decode("utf-8-sig", errors="ignore")
        for token in (
            'tools\\ffmpeg',
            'tools\\node',
            'PYTHONIOENCODING',
            'SetEnvironmentVariable("PATH", $null, "Process")',
        ):
            if token not in text:
                problems.append(f"start_record.ps1 缺少运行时加固：{token}")

    setup_script = release_dir / "scripts" / "setup_environment.ps1"
    if setup_script.exists():
        raw = setup_script.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            problems.append("setup_environment.ps1 必须使用 UTF-8 BOM。")
        text = raw.decode("utf-8-sig", errors="ignore")
        for token in ("tools\\node\\node.exe", "recorder runtime imports passed", "-m pip check"):
            if token not in text:
                problems.append(f"setup_environment.ps1 缺少安装验收：{token}")

    logger_path = release_dir / "DouyinLiveRecorder" / "src" / "logger.py"
    if logger_path.exists():
        logger_text = logger_path.read_text(encoding="utf-8-sig", errors="ignore")
        if "colorize=True" in logger_text:
            problems.append("录制器文件日志仍强制输出 ANSI 颜色码。")

    for path in release_dir.rglob("*"):
        relative = path.relative_to(release_dir)
        if path.is_file():
            if path.name.lower() in FORBIDDEN_FILES:
                problems.append(f"发布包携带敏感/个人文件：{relative}")
            elif path.suffix.lower() == ".pid":
                problems.append(f"发布包携带运行残留文件：{relative}")
        elif path.is_dir():
            if path.name == ".venv":
                problems.append(f"发布包不应携带虚拟环境：{relative}")
            elif path.name.lower() in USER_DATA_DIRS and relative.parent == Path("."):
                if any(item.is_file() for item in path.rglob("*")):
                    problems.append(f"用户数据目录应为空：{relative}")
    return problems


def check_version_consistency(project_dir):
    """确认 app.py 与安装器声明的版本一致，返回问题列表。"""
    project_dir = Path(project_dir)
    app_py = project_dir / "app.py"
    setup_py = project_dir / "installer" / "setup_launcher.py"
    problems = []
    if not (app_py.exists() and setup_py.exists()):
        return problems
    app_version = read_declared_version(app_py)
    setup_version = read_declared_version(setup_py)
    if app_version and setup_version and app_version != setup_version:
        problems.append(
            f"版本号不一致：app.py 为 {app_version}，installer/setup_launcher.py 为 {setup_version}。"
        )
    return problems


def main(argv):
    project_dir = Path(__file__).resolve().parent.parent
    release_dir = (
        Path(argv[1])
        if len(argv) > 1
        else project_dir / "work" / "release_2.2" / "LiveAutoClipper"
    )
    problems = check_release_dir(release_dir) + check_version_consistency(project_dir)
    if problems:
        print(f"发布校验未通过（{len(problems)} 项问题）：")
        for problem in problems:
            print(f"  ✗ {problem}")
        return 1
    print(f"发布校验通过：{release_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
