# -*- coding: utf-8 -*-
"""队列管理：生成 / 查看 / 审批 / 执行 + 数据库读取。

发送侧：
  python wmbot.py demo                 生成演示队列（测试内容→两个虚构群）
  python wmbot.py show queues/xxx.jsonl   渲染待发清单供人工确认
  python wmbot.py approve queues/xxx.jsonl   人工确认后批准
  python wmbot.py run queues/xxx.jsonl --dry    干跑：导航+粘贴+清除，绝不发送
  python wmbot.py run queues/xxx.jsonl --send   真发（必须已批准 + 发送时段内）
  python wmbot.py log                  查看最近日志

读取侧（数据库直读，需先完成一次性密钥抓取）：
  python dbkey_extract.py              一次性密钥抓取（需用户配合重启微信）
  python wmbot.py read-decrypt         解密 session/contact/message 库副本
  python wmbot.py read-demo "示例班群"   打印该群最近消息验证读取端
"""
import io
import json
import os
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import config
import sender


def load_queue(path):
    items = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("//"):
                items.append(json.loads(line))
    return items


def save_queue(path, items):
    with open(path, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def cmd_demo():
    items = [
        {"task": "TEST", "target": "示例班群",
         "content": "【RPA管线测试】这条是干跑测试消息，不会真实发送。\n第二行内容用于测试多行粘贴。",
         "note": "演示队列"},
        {"task": "TEST", "target": "示例家长群",
         "content": "【RPA管线测试】家长群干跑测试消息，不会真实发送。",
         "note": "演示队列"},
    ]
    path = os.path.join(config.QUEUE_DIR, f"demo_{time.strftime('%m%d_%H%M')}.jsonl")
    save_queue(path, items)
    print("演示队列已生成:", path)


def cmd_show(path):
    items = load_queue(path)
    approved = all(it.get("approved") for it in items)
    print(f"队列 {path}：共 {len(items)} 条，审批状态: {'已批准' if approved else '未批准'}")
    for i, it in enumerate(items):
        dup = " [72h内重复→将跳过]" if sender.is_dup(it["content"]) else ""
        print(f"--- 第{i+1}条 [{it.get('task','?')}] → {it['target']}{dup}")
        print("    " + it["content"].replace("\n", "\n    "))


def cmd_approve(path):
    items = load_queue(path)
    for it in items:
        it["approved"] = True
    save_queue(path, items)
    print(f"已批准 {len(items)} 条。注意：批准≠发送，还需执行 run --send")


def cmd_run(path, dry):
    items = load_queue(path)
    if not dry:
        if not all(it.get("approved") for it in items):
            print("拒绝：队列未全部批准。先人工核对内容，再 approve。")
            return
        if not sender.in_send_window():
            print("拒绝：当前不在发送时段（07:30-22:00）。如甲方本人手动触发，加 --force。")
            return
    print(f"=== {'干跑（绝不发送）' if dry else '真实发送'}：{len(items)} 条 ===")
    sender.run_queue(items, dry=dry)


def cmd_log():
    if os.path.exists(config.RUN_LOG):
        with open(config.RUN_LOG, encoding="utf-8") as f:
            print(f.read()[-3000:])
    else:
        print("暂无日志")


def _need_key():
    if not os.path.exists(config.KEY_FILE):
        print("缺少密钥文件。先执行一次性抓取：python dbkey_extract.py")
        sys.exit(1)
    return open(config.KEY_FILE, encoding="utf-8").read().strip()


def cmd_read_decrypt():
    import dbread
    key = _need_key()
    print("=== 解密数据库副本（原件不动） ===")
    for name, path in config.DB_MAIN.items():
        dbread.decrypt_db(key, path, out_name=f"{name}.db")


def cmd_read_demo(group, limit=10):
    import dbread
    plain_msg = os.path.join(config.BASE, "dbwork", "plain", "message.db")
    plain_contact = os.path.join(config.BASE, "dbwork", "plain", "contact.db")
    if not os.path.exists(plain_msg):
        print("明文库不存在，先执行 read-decrypt")
        sys.exit(1)
    import hashlib, time
    table = f"Msg_{hashlib.md5(group.encode()).hexdigest()}"
    rows = dbread.recent_messages(plain_msg, group, limit)
    cmap = dbread.contact_map(plain_contact) if os.path.exists(plain_contact) else {}
    # 群聊发送者：real_sender_id -> Name2Id id? 4.x 用独立 Name2Id；演示阶段直接显示 id
    print(f"=== {group} 最近 {len(rows)} 条 ===")
    for t, ltype, sender_id, content in rows:
        ts = time.strftime("%m-%d %H:%M", time.localtime(t)) if isinstance(t, int) else t
        tname = dbread.MSG_TYPE_NAMES.get(ltype, str(ltype))
        text = content if len(content) <= 60 else content[:60] + "…"
        text = text.replace("\n", "⏎")
        print(f"  {ts} [{tname}] #{sender_id}: {text}")


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    cmd = args[0]
    if cmd == "demo":
        cmd_demo()
    elif cmd == "show" and len(args) > 1:
        cmd_show(args[1])
    elif cmd == "approve" and len(args) > 1:
        cmd_approve(args[1])
    elif cmd == "run" and len(args) > 1:
        cmd_run(args[1], dry="--send" not in args)
    elif cmd == "log":
        cmd_log()
    elif cmd == "read-decrypt":
        cmd_read_decrypt()
    elif cmd == "read-demo" and len(args) > 1:
        cmd_read_demo(args[1])
    else:
        print(__doc__)


main()
