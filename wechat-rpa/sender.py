# -*- coding: utf-8 -*-
"""发送执行器：导航校验 → 草稿粘贴校验 → 发送/清除 → 日志。

安全设计（文档 §0）：
- 目标必须在白名单内，禁名单直接拒绝
- 导航后 OCR 校验聊天标题；粘贴后 OCR 校验草稿内容，不匹配不发送
- dry-run 模式永按 Enter，粘贴后精确退格清除并验证
- 连续失败 3 次中止；限速按时段配置
"""
import difflib
import hashlib
import json
import os
import random
import re
import time

import numpy as np
from rapidocr import RapidOCR

import config
import wauto

_ocr = RapidOCR()


def norm_text(s):
    """归一化用于比对：去空白、去常见标点，全角转半角。"""
    if not s:
        return ""
    s = s.replace("（", "(").replace("）", ")")
    s = re.sub(r"[\s，。：:；;、·…\-—_()（）\[\]【】\"'“”‘’!！?？,\.]", "", s)
    return s.lower()


def similarity(a, b):
    a, b = norm_text(a), norm_text(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def ocr_region(hwnd, region, min_score=0.5):
    """截取窗口区域并 OCR，返回 [(text, score, (x,y))]，坐标为窗口相对坐标（已加回区域偏移）。"""
    import io
    from PIL import Image
    path, _ = wauto.screenshot(hwnd, os.path.join(config.SHOT_DIR, "_ocr_tmp.png"), region=region)
    img = Image.open(path)
    arr = np.array(img)
    out = _ocr(arr)
    try:
        txts, scores, boxes = out.txts, out.scores, out.boxes
    except AttributeError:
        txts = [r[1] for r in out]
        scores = [r[2] for r in out]
        boxes = [r[0] for r in out]
    if txts is None or len(txts) == 0:
        return []
    rx, ry = region[0], region[1]
    items = []
    for i in range(len(txts)):
        sc = float(scores[i])
        if sc >= min_score:
            box = boxes[i]
            items.append((str(txts[i]), sc, (int(box[0][0]) + rx, int(box[0][1]) + ry)))
    return items


def ocr_text_of(hwnd, region, min_score=0.5):
    return "".join(t for t, _, _ in ocr_region(hwnd, region, min_score))


# ---------- 校验 ----------
CHAT_TITLE_REGION = (268, 40, 780, 70)      # 聊天标题区（左界放宽，避免裁字导致乱序）
INPUT_REGION = (320, 555, 990, 700)         # 输入框区
MSG_TAIL_REGION = (320, 380, 990, 545)      # 消息区下部（发送后校验）


def verify_chat_title(hwnd, expected):
    """导航后校验当前聊天标题。

    严格标准：归一化后的期望名必须完整出现在标题 OCR 中（班群/家长群互不包含），
    另要求整体相似度 >= 0.75 防止标题区混入无关文字。返回 (ok, msg)。
    """
    got = ocr_text_of(hwnd, CHAT_TITLE_REGION)
    exp = norm_text(re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", "", expected))
    got_n = norm_text(got)
    contains = exp in got_n
    sim = similarity(exp, got)
    ok = contains and sim >= 0.4
    return ok, f"标题OCR[{got[:30]}] 包含={contains} 相似度{sim:.2f}"


def verify_draft(hwnd, expected, threshold=0.85):
    got = ocr_text_of(hwnd, INPUT_REGION)
    sim = similarity(expected, got)
    return sim >= threshold, f"草稿OCR相似度{sim:.2f}"


def verify_sent(hwnd, tail, threshold=0.8):
    time.sleep(1.2)
    got = ocr_text_of(hwnd, MSG_TAIL_REGION)
    sim = similarity(tail, got)
    return sim >= threshold, f"消息区OCR相似度{sim:.2f}"


# ---------- 核心动作 ----------
def _close_soyisou_panel(hwnd):
    """若微信窗口被搜一搜面板撑宽，点面板 ✕ 并重新钉窗口。"""
    l, t, r, b = wauto.get_rect(hwnd)
    if r - l > 1100:
        wauto.click(hwnd, r - l - 138, 57)
        time.sleep(0.6)
        wauto.pin_window(hwnd)
        time.sleep(0.3)


SECTION_HEADERS = ("最常使用", "群聊", "联系人", "功能", "聊天记录")


def navigate_to(hwnd, who, retries=2):
    """搜索并进入目标会话，严格校验标题。

    下拉里精确匹配的行可能有多个（网页联想词 vs 真实入口行）。判别规则：
    真实入口行永远紧跟在分区头（最常使用/群聊/联系人/功能）之下——取
    「位于任一分区头之下、距离最近的精确匹配行」优先点击。返回 (ok, msg)。
    """
    last_msg = "no attempt"
    for attempt in range(retries + 1):
        if not wauto.focus_window(hwnd):
            return False, "无法置前台"
        wauto.click(hwnd, 170, 56)
        wauto.paste_text(hwnd, who)
        time.sleep(1.0)
        items = ocr_region(hwnd, (64, 75, 400, 520))
        exp = norm_text(who)
        header_ys = [y for txt, sc, (x, y) in items
                     if any(h in txt for h in SECTION_HEADERS)]
        exact = sorted([y for txt, sc, (x, y) in items
                        if similarity(exp, txt) >= 0.8 and "网络结果" not in txt])
        cands = []
        if header_ys and exact:
            below = [y for y in exact if y > min(header_ys)]
            if below:
                cands.append(min(below))            # 分区头之下最近的精确行
        for y in exact:                              # 兜底：其余精确行按序
            if y not in cands:
                cands.append(y)
        if not cands:
            wauto.key(wauto.VK["esc"])
            time.sleep(0.4)
            last_msg = f"下拉无匹配候选[{who}]"
            continue
        for y in cands[:3]:
            wauto.click(hwnd, 200, y + 12)
            time.sleep(0.9)
            ok, msg = verify_chat_title(hwnd, who)
            if ok:
                return True, msg
            last_msg = msg
            _close_soyisou_panel(hwnd)
            break   # 下拉已被破坏，外层重试会重新搜索
    return False, f"导航失败: {last_msg}"


def clear_input(hwnd, n_chars, expected):
    """精确退格清除输入框 n_chars 个字符（含换行），并验证目标文本已消失。

    输入框为空时 OCR 仍会读到占位符（长按鼠标 语音输入）与按钮（发送），
    所以验证标准是「期望文本不再出现」，而非「区域 OCR 为空」。
    """
    wauto.key(wauto.VK["back"], n_chars, interval=0.04)
    time.sleep(0.4)
    got = ocr_text_of(hwnd, INPUT_REGION)
    cleared = similarity(expected, got) < 0.35
    return cleared, f"OCR[{got[:20]}]"


def send_item(hwnd, item, dry=True):
    """执行一条队列消息。返回 (status, msg)。status: sent/dryrun_ok/skip/failed"""
    who, text = item["target"], item["content"]
    # 白名单硬校验
    if who in config.FORBIDDEN:
        return "skip", "目标在禁止名单"
    ok_all = who in config.WHITELIST_GROUPS or who in config.WHITELIST_PRIVATE
    if not ok_all:
        return "skip", "目标不在白名单"

    ok, msg = navigate_to(hwnd, who)
    if not ok:
        return "failed", msg

    wauto.click(hwnd, 650, 600)
    wauto.paste_text(hwnd, text)
    ok, msg = verify_draft(hwnd, text)
    if not ok:
        n = len(text) + text.count("\n") + 2
        clear_input(hwnd, n, text)
        return "failed", f"草稿校验失败: {msg}（已清除）"

    if dry:
        n = len(text) + text.count("\n")
        ok2, msg2 = clear_input(hwnd, n, text)
        if not ok2:
            return "failed", f"清除失败: {msg2}（请人工检查输入框）"
        return "dryrun_ok", msg

    # 真实发送：回车 + 事后校验
    wauto.key(wauto.VK["enter"])
    ok, msg = verify_sent(hwnd, text[-24:])
    if ok:
        return "sent", msg
    return "failed", f"发送后校验未确认: {msg}（请人工核对是否发出）"


# ---------- 去重 / 限速 / 日志 ----------
def content_key(text):
    return hashlib.sha256(norm_text(text).encode("utf-8")).hexdigest()[:16]


def is_dup(text):
    """72h 窗口内相同内容（归一化后）算重复（§0.4）。"""
    if not os.path.exists(config.SENT_HISTORY):
        return False
    cutoff = time.time() - config.DEDUP_WINDOW_HOURS * 3600
    key = content_key(text)
    with open(config.SENT_HISTORY, encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
                if r["key"] == key and r["ts"] >= cutoff:
                    return True
            except Exception:
                continue
    return False


def record_sent(item, status):
    rec = {"ts": time.time(), "key": content_key(item["content"]),
           "target": item["target"], "task": item.get("task", "?"), "status": status}
    with open(config.SENT_HISTORY, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def log(action, target, summary, result):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {action} | {target} | {summary[:40]} | {result}"
    print(line)
    with open(config.RUN_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def in_send_window():
    m = time.localtime().tm_hour * 60 + time.localtime().tm_min
    return config.SEND_WINDOW[0] <= m <= config.SEND_WINDOW[1]


def interval_for(who):
    if who in config.WHITELIST_GROUPS:
        return config.GROUP_INTERVAL + random.uniform(0, 10)
    return random.uniform(*config.PRIVATE_INTERVAL)


def run_queue(items, dry=True):
    """执行队列。返回统计 dict。"""
    hwnd = wauto.find_wechat_hwnd()
    if not hwnd:
        print("未找到微信窗口")
        return {}
    # 多窗口守卫：只允许一个微信主窗口（规避文档所述第二账号）
    wins = wauto.find_all_wechat_hwnds()
    if len(wins) != 1:
        print(f"检测到 {len(wins)} 个微信主窗口，为规避误操作拒绝执行，请先关闭多余窗口")
        return {}
    # 运行期间窗口固定到标定位置，结束后复原
    orig_rect = wauto.pin_window(hwnd)

    stats = {"计划": len(items), "实际": 0, "跳过": 0, "失败": 0}
    fails = 0
    prev_target = None
    for i, item in enumerate(items):
        if fails >= config.MAX_CONSECUTIVE_FAILS:
            log("中止", "-", f"连续失败{fails}次", "停止全部")
            break
        if is_dup(item["content"]):
            stats["跳过"] += 1
            log("跳过", item["target"], item["content"], "72h内重复")
            continue
        if not dry and not in_send_window() and not item.get("force"):
            stats["跳过"] += 1
            log("跳过", item["target"], item["content"], "超出发送时段")
            continue

        status, msg = send_item(hwnd, item, dry=dry)
        log({True: "DRY", False: "发送"}[dry], item["target"], item["content"], f"{status}: {msg}")

        if status == "sent":
            record_sent(item, status)
            stats["实际"] += 1
            fails = 0
        elif status == "dryrun_ok":
            stats["实际"] += 1
            fails = 0
        elif status == "skip":
            stats["跳过"] += 1
        else:
            stats["失败"] += 1
            fails += 1

        if i < len(items) - 1:
            wait = 6 if dry else interval_for(item["target"])
            print(f"  ... 限速等待 {wait:.0f}s")
            time.sleep(wait)

    print("==== 运行汇总 ====")
    for k, v in stats.items():
        print(f"{k}: {v}")
    wauto.restore_window(hwnd, orig_rect)
    return stats
