"""Only exercise an empty File Transfer Assistant draft, never send."""
import secrets
import time
from win_probe import window, capture, identify, make_engine, auto, TARGET, u

def locate(engine):
    win=window()
    hwnd=win.NativeWindowHandle
    if not identify(engine,capture(hwnd)):
        raise RuntimeError('TITLE_MISMATCH')
    found=[]
    def visit(node,depth):
        if depth>24 or node.ClassName=='Chrome_WidgetWin_0':
            return
        if node.ControlTypeName in ('ListControl','TreeControl','DocumentControl','ToolBarControl'):
            return
        if node.ControlTypeName=='EditControl':
            if node.ClassName=='mmui::ChatInputField' and node.Name==TARGET and node.IsEnabled and not node.IsOffscreen:
                found.append(node)
            return
        for child in node.GetChildren():
            visit(child,depth+1)
    visit(win,0)
    if len(found)!=1:
        raise RuntimeError('NO_VERIFIED_EDITOR')
    editor=found[0]
    pattern=editor.GetPattern(auto.PatternId.ValuePattern)
    if not pattern or pattern.IsReadOnly:
        raise RuntimeError('NO_WRITABLE_VALUE')
    rid=tuple(editor.GetRuntimeId())
    if not rid or not identify(engine,capture(hwnd)):
        raise RuntimeError('CONTEXT_CHANGED')
    return (hwnd,rid),pattern

def exercise(resolve):
    ident,field=resolve()
    if field.Value!='':
        return 'DRAFT_OCCUPIED'
    token='RPA-'+secrets.token_hex(4)
    try:
        field.SetValue(token,waitTime=0)
        current,field=resolve()
        if current!=ident or field.Value!=token:
            return 'CHECK_MANUALLY'
        field.SetValue('',waitTime=0)
        current,field=resolve()
        return 'VERIFIED_CLEARED' if current==ident and field.Value=='' else 'CHECK_MANUALLY'
    except Exception:
        return 'CHECK_MANUALLY'

if __name__=='__main__':
    import sys
    if sys.argv[1:]!=['--temporary-draft']:
        sys.exit('Explicit --temporary-draft required')
    engine=make_engine()
    fg=u.GetForegroundWindow()
    start=time.perf_counter()
    try:
        result=exercise(lambda: locate(engine))
    except RuntimeError as e:
        sys.exit(str(e))
    print(result,round(time.perf_counter()-start,3),'same_foreground',fg==u.GetForegroundWindow())
    sys.exit(0 if result=='VERIFIED_CLEARED' else 1)
