# 直播录制切片助手

这是一个 Windows 桌面软件，用来调用 `G:\LiveAutoClipper` 里的 DouyinLiveRecorder、FunClip 和剪辑脚本。

## 用户使用

1. 打开 `直播录制切片助手.exe`
2. 输入你提供的授权密钥
3. 在软件里粘贴要录制的抖音直播间链接
4. 点击 `导入直播间` 或直接点击 `开始录制`
5. 后续可使用 `停止录制`、`完整转写`、`分段转写`、`剪出片段`

## 直播间配置

软件初始不填写任何默认直播间。用户输入直播间链接后，会写入：

```text
G:\LiveAutoClipper\DouyinLiveRecorder\config\URL_config.ini
```

## 授权说明

新版授权不再要求用户提供设备码。你只需要用管理员工具生成一次性密钥，用户输入密钥即可激活。

注意：当前是离线授权版，密钥会在用户本机记录为已使用，防止同一台机器重复使用同一个密钥。如果你需要“任何电脑、任何地方都绝对只能使用一次”，需要增加联网授权服务器。

## 新设备注意

新设备需要准备完整的 `G:\LiveAutoClipper` 目录，包括：

- `G:\LiveAutoClipper\DouyinLiveRecorder`
- `G:\LiveAutoClipper\FunClip`
- `G:\LiveAutoClipper\scripts`
- `G:\LiveAutoClipper\records`
- `G:\LiveAutoClipper\transcripts`
- `G:\LiveAutoClipper\clips`

如果 `G:\LiveAutoClipper\FunClip\.venv\Scripts\python.exe` 不存在，需要先运行：

```powershell
powershell -ExecutionPolicy Bypass -File G:\LiveAutoClipper\scripts\install_funclip_env.ps1
```
