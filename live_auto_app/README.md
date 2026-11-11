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

### v3 签名密钥（Ed25519）

- 授权密钥使用 Ed25519 私钥签名，软件只内置公钥（`license_core.py` 中的 `LICENSE_PUBLIC_KEY`），无法用软件本身伪造密钥。
- 私钥文件 `license_private_key.pem` 只放在管理员电脑：源码运行时放在 `live_auto_app\` 下，打包后放在 `授权密钥生成器.exe` 同目录；也可用环境变量 `LIVEAUTO_LICENSE_PRIVATE_KEY_FILE` 指定路径。
- 私钥已加入 `.gitignore`，**绝不能提交或随安装包分发**；请离线备份，丢失后只能重新生成密钥对、发布新版并给所有用户换发密钥。
- 生成密钥：`python keygen.py --note 客户名 [--expires 2027-01-01T00:00:00]`。
- 更换密钥对：`python keygen.py --init-keys`（需先移走旧私钥），把输出的公钥写入两个 `license_core.py` 后重新打包。
- 旧 v2 密钥和旧版激活记录不再有效，升级后用户需输入新的 v3 密钥重新激活。
- 打包环境需要安装 `cryptography==41.0.7`（Python 3.9.0 无法加载更新版本的 Rust 扩展）。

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
