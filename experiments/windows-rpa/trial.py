"""One-shot trial for a specific dark, split-pane layout. No Enter or clipboard."""
import sys,time
from win_probe import u,window,identify,capture,make_engine,np
TOKEN='TEST'
def read(ocr,hwnd,token=TOKEN):
    if window().NativeWindowHandle!=hwnd:
        raise RuntimeError('WINDOW_CHANGED')
    a=capture(hwnd)
    if not identify(ocr,a):
        raise RuntimeError('WRONG_CHAT')
    # Narrow split panel layout only. Check the send label and canvas.
    label=ocr(a[646:669,560:599].copy(),use_det=False,use_cls=False)
    if tuple(label.txts or ())!=('发送',):
        raise RuntimeError('OTHER_LAYOUT')
    canvas=a[556:640,278:613].copy()
    y,x=np.where(canvas.max(axis=2)>90)
    if np.any(y>=26) or np.any(x>75):
        raise RuntimeError('OTHER_CONTENT')
    if len(x)==0 or (x.max()<=10 and np.ptp(x)<=2):
        return 'EMPTY'
    text=ocr(a[556:584,279:358].copy(),use_det=False,use_cls=False)
    if tuple(text.txts or ())==(token,) and text.scores[0]>.95:
        return 'TOKEN'
    return 'OTHER'

def run(ocr,write=False):
    hwnd=window().NativeWindowHandle
    state=read(ocr,hwnd)
    if not write or state!='EMPTY':
        return state
    if u.GetForegroundWindow()!=hwnd:
        return 'NOT_FOREGROUND'
    for ch in TOKEN:
        if not u.PostMessageW(hwnd,0x102,ord(ch),1):
            return 'CHECK_MANUALLY'
    time.sleep(.15)
    if read(ocr,hwnd)!='TOKEN' or u.GetForegroundWindow()!=hwnd:
        return 'CHECK_MANUALLY'
    for _ in TOKEN:
        if not u.PostMessageW(hwnd,0x100,8,0xE0001) or not u.PostMessageW(hwnd,0x101,8,0xC00E0001):
            return 'CHECK_MANUALLY'
    time.sleep(.15)
    return 'VERIFIED_CLEARED' if read(ocr,hwnd)=='EMPTY' else 'CHECK_MANUALLY'

if __name__=='__main__':
    print(run(make_engine(),sys.argv[1:]==['--temporary-draft']))

