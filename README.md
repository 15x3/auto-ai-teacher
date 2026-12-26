# Auto AI Teacher

Windows 微信桌面 RPA。先读 [交接约定](HANDOFF.md) 和 [当前问题](DEV-ISSUES.md)。

| 位置 | 用途 |
| --- | --- |
| wechat-rpa/ | 现用命令行与发送执行器。保持该子目录为运行工作目录 |
| experiments/windows-rpa/ | 独立实验。内存截图、局部识别、文件传输助手短草稿验证。未接入正式发送 |
| 根目录 DEV-ISSUES.md | 双方唯一共享问题台账 |
| wechat-rpa/DEV-ISSUES.md | 迁移前的私有原始记录，仅供本机查阅 |

## 本机检查

现有机器已带本机配置。不要覆盖它。在仓库根目录运行以下离线检查，不操作微信。

```powershell
git status --short --branch
python -B -m unittest discover -s experiments/windows-rpa
```

## 新机器

使用 Windows 交互桌面。参考环境为 Python 3.14.5。仅在新克隆中运行以下初始化步骤。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .\wechat-rpa\config.py)) {
    Copy-Item .\wechat-rpa\config.example.py .\wechat-rpa\config.py
}
.\.venv\Scripts\python.exe -B -m unittest discover -s experiments/windows-rpa
```

模板默认不放行任何目标。首次实际使用 OCR 可能需要另行准备模型。新克隆仅含 Windows RPA 主线和实验代码。私有配置、历史、旧探针、数据库相关工具和第三方目录只留在迁移机器，旧 CLI 中的数据库子命令不属于可移植版本。换机前要核对历史去重数据，避免重复执行。

## 当前限制

正式版仍使用固定坐标和宽松标题匹配。演示对象已替换为虚构群。干跑会改变窗口、剪贴板和输入框。离线测试通过不等于真实发送安全。详见 [变更记录](CHANGELOG.md)。
