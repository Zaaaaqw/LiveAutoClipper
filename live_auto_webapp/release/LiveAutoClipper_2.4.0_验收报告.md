# LiveAutoClipper 2.4.0 验收报告

## 本版新增

- 在主界面增加“字幕视频”面板。
- 自动按所选视频查找绑定的 `latest_segments.csv`，生成标准 SRT 时间轴。
- 支持 16–64 字号、顶部/底部位置、白色/黄色字幕。
- 使用内置 FFmpeg/libass 将字幕直接烧录到 MP4 画面。
- 字幕成品统一输出到 `subtitled`，升级和卸载时按用户数据保留。
- 修正带额外文本的抖音直播间地址提取，只保留数字房间号。

## 验收结果

- Python 自动化测试：26/26 通过。
- JavaScript 语法检查：通过。
- 主程序 `--self-test`：退出码 0。
- 发布目录脱敏与完整性检查：通过。
- 真实字幕烧录：通过；6.014 秒测试 MP4 包含 H.264 视频和 AAC 音频。
- 中文字体渲染：通过；Microsoft YaHei 被 libass/DirectWrite 正确加载。
- 安装器 `--self-test`：退出码 0，成功解压并验证主程序、Python、FFmpeg、Node.js 和字幕脚本。

## 正式安装包

- 文件：`LiveAutoClipper_Setup_2.4.0.exe`
- 大小：184951622 字节
- SHA-256：`2d30c8d85dcba8fc8ff262a9f373fb7b7dfd3461d9e959dfcdfdd39f392512bf`

## 使用路径

完成转写后，在“字幕视频”中选择显示“有文稿”的视频，设置样式并点击“导出字幕视频”。成品位于安装目录的 `subtitled`。
