"""Single diagnostic cycle. Default is read-only. See README for limitations."""
import sys,time,threading,json
from trial import window,u,read,make_engine,TOKEN

def cycle(engine,mode='probe',token=TOKEN):
    if token not in ('TEST','测试'):
        raise ValueError('UNSUPPORTED_TOKEN')
    h=window().NativeWindowHandle
    front=u.GetForegroundWindow()
    if not front or mode not in ('probe','foreground','background'):
        raise RuntimeError('BAD_CONTEXT')
    if mode!='probe' and (front==h)!=(mode=='foreground'):
        raise RuntimeError('WRONG_MODE')
    stop=threading.Event()
    stats=dict(background=h!=front, samples=0, foreground_changed=False)
    def watch():
        while not stop.is_set():
            stats['samples']+=1
            if u.GetForegroundWindow()!=front:
                stats['foreground_changed']=True
                stats.setdefault('first_change_ms',round((time.perf_counter()-start)*1000))
                if u.GetForegroundWindow()==h:
                    stats['wechat_became_foreground']=True
            stop.wait(.01)
    worker=threading.Thread(target=watch,daemon=True)
    start=time.perf_counter()
    worker.start()
    def elapsed():
        return round(1000*(time.perf_counter()-start))
    def post(code,key,flags):
        if not u.PostMessageW(h,code,key,flags):
            raise RuntimeError('POST_FAILED')
    def expect(target):
        deadline=time.perf_counter()+.8
        while True:
            state=read(engine,h,token)
            if state==target:
                return True
            if state=='OTHER' or time.perf_counter()>=deadline:
                return False
            time.sleep(.04)
    stats['status']='BLOCKED'
    try:
        stats['before']=read(engine,h,token)
        if mode=='probe' or stats['before']!='EMPTY':
            return stats
        if read(engine,h,token)!='EMPTY' or stats['foreground_changed'] or u.GetForegroundWindow()!=front:
            return stats
        stats['status']='CHECK_MANUALLY'
        stats['start_write_ms']=elapsed()
        for ch in token:
            post(0x102,ord(ch),1)
        if not expect('TOKEN'):
            return stats
        stats['verified_ms']=elapsed()
        if read(engine,h,token)!='TOKEN':
            return stats
        for _ in token:
            post(0x100,8,0xE0001)
            post(0x101,8,0xC00E0001)
        if not expect('EMPTY'):
            return stats
        stats['cleared_ms']=elapsed()
        time.sleep(.25)
        if read(engine,h,token)=='EMPTY':
            stats['status']='VERIFIED_CLEARED'
        return stats
    except Exception as exc:
        stats['error']=str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
        return stats
    finally:
        stop.set()
        worker.join()
        stats['elapsed_ms']=elapsed()
        stats['same_end']=u.GetForegroundWindow()==front

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--temporary-draft',choices=['foreground','background'])
    parser.add_argument('--chinese',action='store_true')
    args=parser.parse_args()
    engine=make_engine()
    result=cycle(engine,args.temporary_draft or 'probe','测试' if args.chinese else TOKEN)
    print(json.dumps(result))
    if args.temporary_draft and result['status']!='VERIFIED_CLEARED':
        sys.exit(1)

