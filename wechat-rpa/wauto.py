# -*- coding: utf-8 -*-
"""微信 4.x RPA 辅助原语：窗口定位 / 焦点 / 截图 / 点击 / 按键 / 剪贴板。

坐标体系：全程物理像素（DPI aware）。所有坐标以窗口客户区左上角为原点。
"""
import ctypes
import ctypes.wintypes as wt
import time

from PIL import ImageGrab
import uiautomation as auto

# ---------- DPI ----------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
kernel32.QueryFullProcessImageNameW.argtypes = [
    ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(wt.DWORD)]

WM_CLASS = "mmui::MainWindow"
WM_TITLE = "微信"

# 固定布局：实验与后续运行统一使用该窗口矩形（物理像素）
PIN_LEFT, PIN_TOP, PIN_W, PIN_H = 60, 60, 1000, 700


# ---------- 窗口 ----------
def _pid_is_weixin(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return False
    try:
        buf = ctypes.create_unicode_buffer(260)
        size = wt.DWORD(260 * 2)
        ok = kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return ok and buf.value.lower().endswith("\\weixin.exe")
    finally:
        kernel32.CloseHandle(h)


def find_wechat_hwnd():
    """返回微信主窗口 hwnd（Win32 标题'微信' + 进程为 Weixin.exe）。"""
    hwnd = user32.FindWindowW(WM_CLASS, None)  # mmui::MainWindow（若存在）
    if hwnd and _pid_is_weixin(hwnd):
        return hwnd
    # 兜底：Qt 顶层类 + 标题"微信"
    hwnd = user32.FindWindowW("Qt51514QWindowIcon", WM_TITLE)
    if hwnd and _pid_is_weixin(hwnd):
        return hwnd
    hwnd = user32.FindWindowW(None, WM_TITLE)
    if hwnd and _pid_is_weixin(hwnd):
        return hwnd
    return None


def find_all_wechat_hwnds():
    """枚举所有 Weixin.exe 的可见主窗口。"""
    results = []
    hwnd = 0
    while True:
        hwnd = user32.FindWindowExW(None, hwnd, "Qt51514QWindowIcon", None)
        if not hwnd:
            break
        buf = ctypes.create_unicode_buffer(128)
        user32.GetWindowTextW(hwnd, buf, 128)
        if buf.value == WM_TITLE and _pid_is_weixin(hwnd) and user32.IsWindowVisible(hwnd):
            results.append(hwnd)
    return results


def get_rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def pin_window(hwnd):
    """把微信窗口移动到固定位置和大小，返回原始矩形以便复原。"""
    orig = get_rect(hwnd)
    user32.MoveWindow(hwnd, PIN_LEFT, PIN_TOP, PIN_W, PIN_H, True)
    time.sleep(0.3)
    return orig


def restore_window(hwnd, rect):
    l, t, r, b = rect
    user32.MoveWindow(hwnd, l, t, r - l, b - t, True)


def focus_window(hwnd, retries=4):
    """把微信置前台；若窗口被隐藏（如 Esc 收进托盘）先恢复显示。"""
    if not user32.IsWindowVisible(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        time.sleep(0.4)
    for _ in range(retries):
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.35)
        if user32.GetForegroundWindow() == hwnd:
            return True
        # 模拟一次 ALT 释放前台锁定，再试
        user32.keybd_event(0x12, 0, 0, 0)      # ALT down
        user32.keybd_event(0x12, 0, 2, 0)      # ALT up
        time.sleep(0.15)
    return False


# ---------- 鼠标 / 键盘 ----------
def _client_to_screen(hwnd, x, y):
    pt = wt.POINT(x, y)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y


def click(hwnd, x, y):
    """点击窗口客户区坐标 (x, y)。"""
    sx, sy = _client_to_screen(hwnd, x, y)
    click_abs(sx, sy)


def click_abs(sx, sy):
    """点击屏幕绝对坐标。"""
    user32.SetCursorPos(sx, sy)
    time.sleep(0.12)
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.06)
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    time.sleep(0.15)


def right_click(hwnd, x, y):
    sx, sy = _client_to_screen(hwnd, x, y)
    user32.SetCursorPos(sx, sy)
    time.sleep(0.12)
    user32.mouse_event(0x0008, 0, 0, 0, 0)  # RIGHTDOWN
    time.sleep(0.06)
    user32.mouse_event(0x0010, 0, 0, 0, 0)  # RIGHTUP
    time.sleep(0.15)


def key(vk, times=1, interval=0.08):
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.03)
        user32.keybd_event(vk, 0, 2, 0)
        time.sleep(interval)


KEY_CTRL_V = lambda: (user32.keybd_event(0x11, 0, 0, 0), user32.keybd_event(0x56, 0, 0, 0),
                      time.sleep(0.03), user32.keybd_event(0x56, 0, 2, 0),
                      user32.keybd_event(0x11, 0, 2, 0))
KEY_CTRL_A = lambda: (user32.keybd_event(0x11, 0, 0, 0), user32.keybd_event(0x41, 0, 0, 0),
                      time.sleep(0.03), user32.keybd_event(0x41, 0, 2, 0),
                      user32.keybd_event(0x11, 0, 2, 0))

VK = {"esc": 0x1B, "enter": 0x0D, "back": 0x08, "tab": 0x09, "down": 0x28}


# ---------- 剪贴板 ----------
def set_clipboard_text(text):
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    kernel32 = ctypes.windll.kernel32
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    if not user32.OpenClipboard(0):
        raise OSError("OpenClipboard failed")
    try:
        user32.EmptyClipboard()
        data = text.encode("utf-16-le") + b"\x00\x00"
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            raise OSError("GlobalAlloc failed")
        p = kernel32.GlobalLock(h)
        if not p:
            raise OSError("GlobalLock failed")
        ctypes.memmove(p, data, len(data))
        kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            raise OSError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


def paste_text(hwnd, text):
    """把文本放入剪贴板并在当前焦点控件粘贴。"""
    set_clipboard_text(text)
    time.sleep(0.15)
    KEY_CTRL_V()
    time.sleep(0.2)


def drag_abs(sx0, sy0, sx1, sy1, steps=12):
    """屏幕绝对坐标拖拽（按住左键平滑移动）。"""
    user32.SetCursorPos(sx0, sy0)
    time.sleep(0.15)
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.12)
    for i in range(1, steps + 1):
        x = sx0 + (sx1 - sx0) * i // steps
        y = sy0 + (sy1 - sy0) * i // steps
        user32.SetCursorPos(x, y)
        time.sleep(0.03)
    time.sleep(0.12)
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    time.sleep(0.2)


def drag(hwnd, x0, y0, x1, y1, steps=12):
    sx0, sy0 = _client_to_screen(hwnd, x0, y0)
    sx1, sy1 = _client_to_screen(hwnd, x1, y1)
    drag_abs(sx0, sy0, sx1, sy1, steps)


def scroll(hwnd, x, y, notches):
    """在窗口客户区 (x,y) 处滚动滚轮，notches 正数向上/负数向下。"""
    sx, sy = _client_to_screen(hwnd, x, y)
    user32.SetCursorPos(sx, sy)
    time.sleep(0.15)
    user32.mouse_event(0x0800, 0, 0, notches * 120, 0)  # WHEEL
    time.sleep(0.4)


# ---------- 截图 ----------
def screenshot(hwnd, path, region=None):
    """截取窗口区域（物理像素，region 相对窗口左上角）。"""
    l, t, r, b = get_rect(hwnd)
    if region:
        rl, rt, rr, rb = region
        box = (l + rl, t + rt, l + rr, t + rb)
    else:
        box = (l, t, r, b)
    img = ImageGrab.grab(bbox=box, all_screens=True)
    img.save(path)
    return path, img.size


def screenshot_screen(path, margin=350):
    """截取微信主窗口外扩 margin 像素的屏幕区域，用于捕捉弹出菜单/对话框。"""
    hwnd_wx = find_wechat_hwnd()
    if not hwnd_wx:
        raise RuntimeError("screenshot_screen: 未找到微信主窗口")
    l, t, r, b = get_rect(hwnd_wx)
    box = (max(0, l - margin), max(0, t - margin), r + margin, b + margin)
    img = ImageGrab.grab(bbox=box, all_screens=True)
    img.save(path)
    return path, img.size, box
