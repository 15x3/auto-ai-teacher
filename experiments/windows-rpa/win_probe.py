"""Read-only Windows WeChat probe. No screen fallback, no disk captures."""
import ctypes as c
from ctypes import wintypes as wt
import time
import os
import numpy as np
import uiautomation as auto

u,g,k=c.windll.user32,c.windll.gdi32,c.windll.kernel32
P,I=c.c_void_p,c.c_int
def bind(lib,name,result,*args):
    fn=getattr(lib,name)
    fn.restype,fn.argtypes=result,args
    return fn
bind(u,'GetWindowDC',P,P)
bind(u,'ReleaseDC',I,P,P)
bind(u,'PrintWindow',I,P,P,I)
bind(g,'CreateCompatibleDC',P,P)
bind(g,'CreateCompatibleBitmap',P,P,I,I)
bind(g,'SelectObject',P,P,P)
bind(g,'GetBitmapBits',I,P,I,P)
bind(g,'DeleteObject',I,P)
bind(g,'DeleteDC',I,P)
bind(k,'OpenProcess',P,I,I,I)
bind(k,'QueryFullProcessImageNameW',I,P,I,P,P)
bind(k,'CloseHandle',I,P)

def weixin(hwnd):
    pid=wt.DWORD()
    u.GetWindowThreadProcessId(hwnd,c.byref(pid))
    h=k.OpenProcess(0x1000,0,pid.value)
    if not h:
        return False
    try:
        buf=c.create_unicode_buffer(1024)
        return bool(k.QueryFullProcessImageNameW(h,0,buf,c.byref(wt.DWORD(len(buf)))) and
                    os.path.basename(buf.value).lower()=='weixin.exe')
    finally:
        k.CloseHandle(h)

def window():
    found=[x for x in auto.GetRootControl().GetChildren()
           if x.ClassName in ('Qt51514QWindowIcon','mmui::MainWindow')
           and x.Name=='微信' and weixin(x.NativeWindowHandle)]
    if len(found)!=1:
        raise RuntimeError('NO_UNIQUE_WINDOW')
    w=found[0]
    if u.IsIconic(w.NativeWindowHandle):
        raise RuntimeError('MINIMIZED')
    return w

def capture(hwnd):
    r=wt.RECT()
    if not weixin(hwnd) or not u.GetWindowRect(hwnd,c.byref(r)) or u.IsIconic(hwnd):
        raise RuntimeError('WINDOW_UNAVAILABLE')
    w,h=r.right-r.left,r.bottom-r.top
    if not (650<=w<=5000 and 450<=h<=3200):
        raise RuntimeError('UNSUPPORTED_SIZE')
    dc=u.GetWindowDC(hwnd)
    mem=bmp=old=None
    try:
        if not dc:
            raise RuntimeError('DC_FAILED')
        mem=g.CreateCompatibleDC(dc)
        bmp=g.CreateCompatibleBitmap(dc,w,h)
        if not (mem and bmp):
            raise RuntimeError('BUFFER_FAILED')
        old=g.SelectObject(mem,bmp)
        if not old or not u.PrintWindow(hwnd,mem,2):
            raise RuntimeError('CAPTURE_FAILED')
        a=np.empty((h,w,4),dtype=np.uint8)
        if g.GetBitmapBits(bmp,a.nbytes,a.ctypes.data)!=a.nbytes:
            raise RuntimeError('PIXEL_FORMAT')
        return a[:,:,:3].copy()
    finally:
        if old: g.SelectObject(mem,old)
        if bmp: g.DeleteObject(bmp)
        if mem: g.DeleteDC(mem)
        if dc: u.ReleaseDC(hwnd,dc)

TARGET='文件传输助手'
def make_engine():
    from rapidocr import RapidOCR
    return RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads':2,
                            'EngineConfig.onnxruntime.inter_op_num_threads':1})

def identify(ocr,img):
    if img.shape[:2]!=(700,1000):
        raise RuntimeError('LAYOUT_NOT_CALIBRATED')
    region=img[40:70,273:630,:3].copy()
    if np.ptp(region)<60:
        return False
    result=ocr(region,use_det=False,use_cls=False)
    return bool(tuple(result.txts or ())==(TARGET,) and result.scores[0]>=0.97)

def check(ocr):
    win=window()
    hwnd=win.NativeWindowHandle
    start=time.perf_counter()
    img=capture(hwnd)
    taken=time.perf_counter()
    ok=identify(ocr,img)
    return dict(title_match=ok,background=u.GetForegroundWindow()!=hwnd,
                capture_ms=round((taken-start)*1000),ocr_ms=round((time.perf_counter()-taken)*1000))

if __name__=='__main__':
    engine=make_engine()
    for _ in range(3):
        print(check(engine))
