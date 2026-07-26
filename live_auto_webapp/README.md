# 直播录制切片助手 WebApp

这是 pywebview 版本，用前端页面作为桌面软件界面，通过 Python 后端调用安装目录下的脚本。

- `scripts\start_record.ps1`
- `scripts\stop_record.ps1`
- `scripts\transcribe_latest.ps1`
- `scripts\transcribe_latest_parts.ps1`
- `scripts\merge_transcribe_by_date.ps1`
- `scripts\cut_clip.ps1`

Tkinter 版本继续保留为备用。

## 首次使用与凭据

1. 将完整目录解压到任意本地磁盘，路径中可包含中文和空格。
2. 启动 `直播录制切片助手_web.exe` 并输入授权密钥。
3. 进入“凭据配置”，直接粘贴抖音 Cookie，或导入 `cookies.txt` / Cookie JSON。
4. 软件会自动补全缺失的 `抖音cookie` 配置字段，并把导入内容转换为录制器格式。
5. 其他平台按需在高级设置中选择对应的 Token、账号和密码字段；账号与密码需要分别保存。
6. 软件只向前端返回字段名和配置状态，不回显凭据原文。

凭据保存在 `DouyinLiveRecorder\config\config.ini`，不得把已经填写凭据的目录再次制作成发布包。

## 轻量运行环境

- 发布包内置可移动 Python 3.9 标准运行时和 FFmpeg。
- 发布包不携带 `.venv`。
- 首次授权后自动创建录制器与 FunClip 环境，并通过阿里云镜像下载依赖；失败会切换官方源。
- 安装进度显示在软件中，失败后可以继续重试。
