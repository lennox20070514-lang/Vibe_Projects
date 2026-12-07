# KeyboardMaster

一个只在 Windows 上运行的极简轻量键盘使用统计工具，不依赖任何第三方运行库（源码仅用 Python 标准库）。

## 使用

### 直接运行 exe（免装 Python）

直接下载 **[KeyboardMaster.exe](dist/KeyboardMaster.exe)**（约 12.8 MB，可单独放到任意目录双击使用；首次运行如遇到 Windows SmartScreen 提示，点「更多信息 → 仍要运行」即可）：

```powershell
.\KeyboardMaster.exe               # 启动后台统计并打开界面；已在运行时只打开界面
.\KeyboardMaster.exe --background  # 仅在后台统计（开机自启使用）
.\KeyboardMaster.exe --quit        # 停止后台统计
.\KeyboardMaster.exe --no-autostart # 取消开机自启
```

### 从源码运行 / 打包

双击 `KeyboardMaster.pyw` 即可启动（无控制台窗口），或命令行运行 `pythonw .\keyboard_master.py`。

重新打包单文件 exe：

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

## 界面

- **独立原生窗口**：使用 Windows WebView2 无边框窗口（Win11 原生圆角阴影、无黑边、无浏览器栏），键盘与总览一屏完整展示、无滚动条。
- **键盘热力（上）**：实时展示今天的按键热力分布。右上角可切换 10 种主流配列：61 / 64 / 68（默认）/ 82 / 84 / 87 / 98 / 100 / 104 / 108 键。
- **总览（下）**：过去一年每天的按键总次数（Mon–Sun 完整排列），鼠标悬停查看当天次数与日期。点击上方键盘上的某个键，总览会切换为该按键的每日趋势。
- 想直接预览界面，用浏览器打开 `ui/index.html` 即可（未连后台时会自动生成预览数据）。

## 隐私与存储

- 使用 Windows 低级键盘钩子（`WH_KEYBOARD_LL`）配合无锁队列被动计数，支持 `Alt+Tab`、`Win+Tab` 等系统组合键，零输入延迟，自动过滤软件模拟按键。
- 只保存「每天每个按键被按下的次数」和每日总次数；**不记录**输入内容、按键顺序、时间戳或窗口信息。
- 数据存储支持双模式自动识别（一年仅几十 KB，每 15 秒及退出时写入）：
  - **默认模式**：保存在 `%LOCALAPPDATA%\KeyboardMaster\stats.json`，移动或更新 exe 不会丢数据，也不会在桌面产生额外文件夹。
  - **便携模式**：在 exe 同级目录新建一个 `data` 文件夹，程序会自动读写同级 `data\stats.json`，方便整包带走。
- 界面仅通过本机 `127.0.0.1:47816` 提供，不联网；WebView2 缓存位于 `%LOCALAPPDATA%\KeyboardMaster\webview`（不含统计数据）。
- 首次启动会自动加入当前用户开机自启（`HKCU\...\Run`），关闭窗口不会停止后台统计。
- Fn 键由键盘固件处理、系统无法收到，因此不计入统计。

## 文件结构

- `keyboard_master.py`：低级键盘监听、数据持久化、本机 HTTP 服务、开机自启
- `KeyboardMaster.pyw`：无控制台双击启动入口
- `ui/index.html`：单文件极简前端界面（无框架）
- `ui/fonts/`：Source Serif 4 可变字体（120 KB）
- `assets/icon.ico` / `make_icon.py`：应用图标与生成脚本
- `build.ps1`：PyInstaller 单文件 exe 打包脚本
