# 正式安装程序

`LiveAutoClipper_Setup_2.2.2.exe` 是面向普通用户的单文件安装向导。

- 默认安装到 `%LOCALAPPDATA%\Programs\LiveAutoClipper`
- 支持用户选择安装位置
- 创建桌面与开始菜单快捷方式
- 注册 Windows 卸载入口
- 覆盖升级时保留录制、文稿、剪辑、主播和录制器配置
- 首次启动继续执行带缓存和失败重试的依赖安装

构建前将初始化发布目录压缩到 `assets\LiveAutoClipper_2.2.2.zip`，再运行：

```powershell
python -m PyInstaller --clean -y LiveAutoClipperSetup.spec
```

正式对外发布前应使用 Authenticode 证书签名安装程序和主程序。
