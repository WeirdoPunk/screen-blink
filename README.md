# 眨眼 (Blink)

> Windows 多屏幕「眨眼」黑幕工具 — 零依赖纯 Win32 ctypes。
> 上下黑幕向中间合拢 → 完全遮盖停留 → 退回两侧打开，模拟人眨眼。

[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078d6)](https://github.com/WeirdoPunk/screen-blink)
[![Dependencies](https://img.shields.io/badge/deps-0%20(纯%20ctypes)-brightgreen)]()
[![Size](https://img.shields.io/badge/exe-~10MB-orange)]()

## 效果

屏幕上下各出现一条黑幕，向中间合拢直到完全遮住屏幕，停留一会儿，再退回两侧 —— 像眨了一下眼。

```
    ┌─────────────┐      ┌─────────────┐      ┌─────────────┐
    │             │      │ ████████████│      │             │
    │             │      │ ████████████│      │             │
    │   (张开)    │  →   │ ████████████│  →   │   (合拢)     │
    │             │      │ ████████████│      │             │
    │             │      │ ████████████│      │             │
    └─────────────┘      └─────────────┘      └─────────────┘
      黑幕在屏外            正在合拢              完全遮住
```

## 特性

- **多屏幕** — 每块屏幕独立黑幕，可全开、只选某几块、只选主屏
- **点击穿透** — 黑幕不吃鼠标，照常操作底下的窗口
- **不抢焦点** — 不进任务栏、不占 Alt-Tab
- **热更新** — 控制面板拖滑杆，引擎实时生效（0.4s 轮询注册表）
- **参数持久化** — 存注册表 `HKCU\Software\Blink`，不生成配置文件
- **全局热键** — F9 暂停/恢复，F10 退出
- **零依赖** — 单文件 exe，纯 ctypes 调 Win32 API，无 Python 运行要求

## 快速开始

### 下载 exe（推荐）

1. 去 [Releases](https://github.com/WeirdoPunk/screen-blink/releases) 下载 `眨眼.exe`
2. 双击打开 → 控制面板
3. 点 **▶ 启动**

### 从源码运行

```bash
# 需要 Python 3.8+ (标准库即可，无第三方依赖)
python blink.py --ui        # 打开控制面板
python blink.py --demo      # 演示模式：眨 3 次自动退出
python blink.py --list      # 列出所有屏幕
```

## 控制面板

```
┌──────────────────────────────┐
│ 眨眼  BLINK          2 块屏幕 │
├──────────────────────────────┤
│ 生效屏幕          全选/全不选 │
│  ☑ [0]  DISPLAY1  1920×1080 ★主屏 │
│  ☑ [1]  DISPLAY2  1920×1080       │
├──────────────────────────────┤
│ 参数                          │
│ 遮盖时长    ━━━━●━━━  0.60s   │
│ 眨眼间隙    ━━●━━━━━  5.0s    │
│ 合拢滑动    ━●━━━━━━  0.13s   │
│ 张开滑动    ━━●━━━━━  0.20s   │
│ 不透明度    ━━━━━━━●  255     │
│ 间隙抖动    ●━━━━━━━━  ±0%    │
├──────────────────────────────┤
│ ▶ 运行中 · PID 12345         │
│ [▶ 启动] [⏹ 停止] [⚡ 演示×3] │
│ v1.1 · F9 暂停 / F10 退出     │
└──────────────────────────────┘
```

| 滑杆 | 说明 | 默认 |
|------|------|------|
| 遮盖时长 | 全黑停留时间 | 0.60s |
| 眨眼间隙 | 两次眨眼间隔 | 5.0s |
| 合拢滑动 | 黑幕滑入时长 | 0.13s |
| 张开滑动 | 黑幕滑出时长 | 0.20s |
| 不透明度 | 255=纯黑, 低=半透明 | 255 |
| 间隙抖动 | 随机化间隔，更自然 | 0 |

## 命令行

```bash
眨眼.exe --list                          # 列出屏幕编号
眨眼.exe -m all                          # 所有屏幕 (默认)
眨眼.exe -m primary                      # 只主屏
眨眼.exe -m 0,2                          # 屏幕 0 和 2
眨眼.exe -m DISPLAY2                     # 按设备名
眨眼.exe --hold 0.8 --gap 4              # 遮盖 0.8s, 间隙 4s
眨眼.exe --jitter 0.3                    # 间隙 ±30% 随机
眨眼.exe --opacity 200                   # 半透明
眨眼.exe --demo                          # 演示 ×3 自动退出
眨眼.exe --no-hotkey                     # 禁用 F9/F10
```

## 从源码打包

```bash
pip install pyinstaller
pyinstaller 眨眼.spec
# 产物: dist/眨眼.exe
```

## 项目结构

```
screen-blink/
├── blink.py          # 全部逻辑 (~830 行, 单文件)
├── blink.bat         # 静默启动器 (pythonw, 无控制台)
├── blink.ico         # 图标
├── 眨眼.spec         # PyInstaller 打包配置
├── 使用说明.md        # 小白友好说明
├── LICENSE
└── dist/
    └── 眨眼.exe      # 打包成品 (~10MB)
```

## 配置存储

参数存注册表，不生成 json 文件：

```
HKCU\Software\Blink
  hold, gap, close_t, open_t, opacity, jitter, monitors
```

旧版 `blink_config.json` 存在时自动一次性导入。

## 常见问题

**双击没反应？** → Windows Defender 拦截了，去「保护历史」允许或加信任。

**黑幕挡住字？** → 拉低「不透明度」滑杆。

**面板关了还在眨？** → 引擎是独立进程，按 F10 退出或重开面板点停止。

**开机自启？** → `Win+R` → `shell:startup` → 放入眨眼.exe 快捷方式。

## License

MIT
