#!/usr/bin/env python3
"""
TermBlast - 系统托盘和全局热键模块
使用 pystray + keyboard 实现

注意：pystray 需要图形界面环境，在无界面环境中会优雅降级
"""
import os
import sys
import webbrowser
import threading
from pathlib import Path

# 添加 backend 目录到路径
sys.path.insert(0, str(Path(__file__).parent))

# 检测是否有图形界面
HAS_DISPLAY = os.environ.get('DISPLAY') is not None

Image = None
pystray = None
keyboard = None

try:
    from PIL import Image
except ImportError:
    print("Pillow 未安装，系统托盘功能将不可用")

try:
    import pystray
except ImportError:
    print("pystray 未安装，系统托盘功能将不可用")

try:
    import keyboard
except ImportError:
    print("keyboard 未安装，全局热键功能将不可用")


# 配置
HOTKEY = "ctrl+shift+space"
POPUP_URL = "http://localhost:5000/popup.html"
FLASK_PORT = 5000


def create_tray_icon():
    """创建系统托盘图标"""
    if Image is None:
        return None

    # 创建一个简单的图标图像
    width = 64
    height = 64
    img = Image.new('RGB', (width, height), color='#4a90e2')

    # 在图像上画一个简单的 T 图标
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 12, 48, 52], fill='white')
    draw.rectangle([28, 12, 36, 52], fill='#4a90e2')

    return img


def open_popup():
    """打开全局搜索窗口"""
    import subprocess

    # 尝试使用系统默认浏览器打开
    try:
        webbrowser.open(POPUP_URL)
        print(f"已打开搜索窗口: {POPUP_URL}")
    except Exception as e:
        print(f"打开浏览器失败: {e}")

    # Windows 系统可以使用以下方式打开独立窗口
    # import subprocess
    # subprocess.Popen(['start', '', POPUP_URL], shell=True)


def start_hotkey_listener(icon=None):
    """启动热键监听"""
    if keyboard is None:
        print("keyboard 模块不可用，跳过热键注册")
        return

    def on_hotkey():
        print("热键触发!")
        open_popup()

    try:
        keyboard.add_hotkey(HOTKEY, on_hotkey)
        print(f"全局热键已注册: {HOTKEY}")
        print("按 ESC 退出...")
        keyboard.wait('esc')
    except ImportError as e:
        if "root" in str(e).lower():
            print()
            print("=" * 50)
            print("错误: 全局热键需要 root 权限")
            print("请使用以下方式运行:")
            print(f"  sudo python3 {__file__}")
            print("=" * 50)
        else:
            print(f"热键监听出错: {e}")
    except Exception as e:
        print(f"热键监听出错: {e}")
    finally:
        if icon:
            icon.stop()


def start_tray():
    """启动系统托盘"""
    if not HAS_DISPLAY:
        print("警告: 未检测到图形界面 (DISPLAY 未设置)，系统托盘功能不可用")
        print("      将仅启用全局热键监听模式")
        print()
        return False

    if pystray is None or Image is None:
        print("pystray 或 Pillow 不可用，无法创建系统托盘")
        return False

    icon_image = create_tray_icon()
    if icon_image is None:
        return

    def on_click(icon, item):
        if str(item) == "打开搜索":
            open_popup()
        elif str(item) == "打开主界面":
            webbrowser.open(f"http://localhost:{FLASK_PORT}")
        elif str(item) == "退出":
            icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("打开搜索", on_click),
        pystray.MenuItem("打开主界面", on_click),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出", on_click),
    )

    icon = pystray.Icon("TermBlast", icon_image, "TermBlast", menu)

    # 在单独线程中运行热键
    hotkey_thread = threading.Thread(target=start_hotkey_listener, args=(icon,), daemon=True)
    hotkey_thread.start()

    # 运行托盘
    icon.run()


def start_hotkey_only():
    """仅启动热键监听（不显示托盘）"""
    print("=" * 50)
    print("TermBlast 全局搜索")
    print("=" * 50)
    print()
    print(f"热键: {HOTKEY}")
    print(f"URL: {POPUP_URL}")
    print()
    print("提示: 请确保 TermBlast 后端服务已启动")
    print()
    start_hotkey_listener()


if __name__ == "__main__":
    # 检查依赖
    missing = []
    if not Image:
        missing.append("Pillow")
    if not pystray:
        missing.append("pystray")
    if not keyboard:
        missing.append("keyboard")

    if missing:
        print(f"警告: 以下依赖未安装，功能可能受限: {', '.join(missing)}")
        print()

    # 如果有图形界面和托盘支持则启动托盘，否则仅热键
    if HAS_DISPLAY and pystray and Image:
        result = start_tray()
        if result is False:
            print("回退到仅热键模式...")
            start_hotkey_only()
    else:
        if not HAS_DISPLAY:
            print("提示: 无图形界面环境，将仅启用全局热键监听")
            print()
        start_hotkey_only()
