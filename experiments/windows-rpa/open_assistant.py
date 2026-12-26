"""Select only the visible File Transfer Assistant sidebar entry. No typing."""
from win_probe import window, capture, identify, make_engine, u, wt, c, TARGET, time, np

def open_assistant(engine):
    h=window().NativeWindowHandle
    a=capture(h)
    if identify(engine,a):
        return 'ALREADY_OPEN'
    r=engine(a[80:675,65:266].copy(),use_cls=False,use_det=True)
    if not r.txts:
        return 'NO_LIST'
    hits=[b for x,s,b in zip(r.txts,r.scores,r.boxes) if x==TARGET and s>=.99]
    if len(hits)!=1:
        return 'NO_UNIQUE_ROW'
    box=hits[0]
    x,y=map(int,box.mean(axis=0))
    x+=65
    y+=80
    if not (115<=box[0][0]+65<=130 and 80<=box[1][0]-box[0][0]<=110 and 105<y<645):
        return 'ROW_GEOMETRY'
    if window().NativeWindowHandle!=h or not np.array_equal(a[y-14:y+14,110:220],capture(h)[y-14:y+14,110:220]):
        return 'ROW_CHANGED'
    rect=wt.RECT()
    if not u.GetWindowRect(h,c.byref(rect)):
        return 'NO_RECT'
    pt=wt.POINT(rect.left+x,rect.top+y)
    if not u.ScreenToClient(h,c.byref(pt)):
        return 'NO_CLIENT'
    lp=pt.x+(pt.y<<16)
    for msg,state in [(0x201,1),(0x202,0)]:
        if not u.PostMessageW(h,msg,state,lp):
            return 'CLICK_FAILED'
    deadline=time.monotonic()+1.5
    while time.monotonic()<deadline:
        time.sleep(.1)
        if identify(engine,capture(h)):
            return 'TITLE_VERIFIED'
    return 'UNCONFIRMED'

if __name__=='__main__':
    import sys
    if sys.argv[1:]!=['--select-assistant']:
        sys.exit('Explicit --select-assistant required')
    fg=u.GetForegroundWindow()
    print(open_assistant(make_engine()),'same_foreground',fg==u.GetForegroundWindow())
