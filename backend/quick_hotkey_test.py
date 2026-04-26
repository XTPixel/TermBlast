#!/usr/bin/env python3
"""
快速原型验证：测试全局热键是否能正常工作
"""
import keyboard
import time

def on_hotkey():
    print('[热键触发成功]')

print("=" * 50)
print("TermBlast 全局热键快速验证")
print("=" * 50)
print()
print("注册热键: Ctrl+Shift+Space")
print("退出: 按 ESC 键")
print()
print("请按下 Ctrl+Shift+Space 测试热键...")
print()

try:
    keyboard.add_hotkey('ctrl+shift+space', on_hotkey)
    keyboard.wait('esc')
except KeyboardInterrupt:
    pass
finally:
    keyboard.unhook_all()
    print()
    print("测试结束")
