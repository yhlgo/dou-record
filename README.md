# 斗地主记牌器

命令行工具，通过**连续截图 + OpenCV 模板匹配**识别牌面，实时统计另外两家的剩余牌，并把记牌器以浮层形式叠加在游戏画面上。

针对 Windows 客户端「欢乐斗地主」开发，牌面识别完全离线，不联网、不读内存。

## 功能

- **记牌器横向表**：按点数（大、小、2、A、K…3）列出对手总牌、对手剩余、左右玩家已出、左右玩家余牌预测、我方已出与剩余，行末带「合计已出」「剩余」
- **画面浮层**：把同一张表画成浅底表格叠加在游戏画面上，可拖动、位置记忆到 `config.yaml`
- **4 区域模板匹配**：我的手牌区、左边出牌区、右边出牌区、底牌区；另有 2 个剩余张数区用于判定地主（17/20）
- **后台抓图线程**：抓图与识别解耦，只保留最新一帧，避免识别耗时长时整段画面丢失
- **帧差预筛**：对局中仅当手牌区 / 地主区画面变化时才跑模板匹配
- **炸弹保护**：出牌区出现 4 张同点数或王炸、我方手上一次少 4 张同点数或两张王时，跳过随后约 1 秒的帧不识别，避免出牌动画重绘导致误累计
- **自动换局**：所有牌区识别为空时自动重置，等待下一局
- **对局记录**：地主确定后把每步的「我的手牌 + 另外两家剩余」写入 `state.json` 的 `history`，便于回溯 bug
- **手动兜底**：`mark` / `unmark` 随时纠正识别结果
- **状态持久化**：进度保存在 `state.json`，中断后可继续

## 环境要求

- Windows（浮层与窗口定位依赖 Win32 API）
- Python 3.10+（开发环境为 Python 3.13）
- 需要完整版 `opencv-python`（`pick` / `template` 会弹 GUI 窗口，headless 版不可用）

## 安装

`.venv` 是每个人本地建的虚拟环境，已在 `.gitignore` 里，不会提交，也拉不到别人的。克隆之后按下面几步建自己的：

```bat
:: 1. 确认 Python（3.10+；Windows 安装时记得勾选 Add python.exe to PATH）
python --version

:: 2. 在仓库根目录建虚拟环境
python -m venv .venv

:: 3. 用 venv 里的 python 升级 pip 并安装依赖（别用全局 pip，免得装到系统环境）
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt

:: 4. 自检：关键依赖都能导入即可
.venv\Scripts\python.exe -c "import cv2, mss, win32gui, yaml, rich, numpy; print('deps ok', cv2.__version__)"
```

之后所有命令都用 venv 里的解释器：

```bat
.venv\Scripts\python.exe main.py run
```

想省事也可以先激活，提示符前会出现 `(.venv)`，之后直接写 `python main.py ...`：

```bat
.venv\Scripts\activate
```

依赖说明（`requirements.txt`）：

| 包 | 用途 |
| --- | --- |
| `mss` | 屏幕截图 |
| `pywin32` | 查找游戏窗口、取窗口坐标 |
| `opencv-python` | 模板匹配，以及 `pick` / `template` 的框选窗口（需完整版，不能是 headless） |
| `numpy` | 匹配结果处理 |
| `PyYAML` | 读写 `config.yaml` |
| `rich` | 终端记牌器表格 |
| `Pillow` | 目前代码未使用，历史遗留依赖，留着不影响运行 |

浮层用的是标准库 `tkinter`，Windows 官方 Python 自带，无需 pip 安装。

常见问题：

- **`pick` / `template` 弹窗报 “The function is not implemented”**：装成了 `opencv-python-headless`。先卸再装完整版（两者共用 `cv2` 目录，必须按这个顺序）：
  ```bat
  .venv\Scripts\python.exe -m pip uninstall -y opencv-python-headless
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  ```
- **想重建环境**：直接删掉 `.venv` 目录，回到第 2 步。
- **装完还跑不起来**：`config.yaml` 与 `templates/` 都不在仓库里，需要按「快速开始」跑 `calibrate` / `template` / `pick` 生成。

## 快速开始

```bat
:: 1. 列出窗口，确认游戏窗口标题
.venv\Scripts\python.exe main.py calibrate --list

:: 2. 按标题定位窗口（会把窗口位置写入 capture 段并输出识别预览）
.venv\Scripts\python.exe main.py calibrate --title 欢乐

:: 3. 采集牌面模板（首次使用必做，按提示逐个框选 3~10、J、Q、K、A、2、小王、大王，以及 17/20 两个数字）
::    模板保存在本地 templates/，已 gitignore，不随仓库分发
.venv\Scripts\python.exe main.py template

:: 4. 框选识别区域：4 个牌区 → 2 个剩余张数区 → 记牌器浮层位置（共 7 步）
.venv\Scripts\python.exe main.py pick

:: 5. 开始连续监控（Ctrl+C 停止）
.venv\Scripts\python.exe main.py run
```

`pick` 操作方式：拖动框选 → `Enter` 确认 → 自动进入下一个；`n` 跳过、`r` 重画、`Esc` 退出。框好的坐标按**相对截图区域的比例**写入 `config.yaml`。

## 命令

| 命令 | 说明 |
| --- | --- |
| `run` | 连续监控 + 终端输出 + 浮层显示 |
| `calibrate --list` | 列出可见窗口标题 |
| `calibrate --title <标题>` | 按标题定位窗口、保存 `capture`、输出一帧识别预览 |
| `calibrate --region X Y W H` | 手动指定截图区域（屏幕像素） |
| `calibrate --full` | 使用整个主屏 |
| `pick` | GUI 依次框选 6 个识别区域 + 浮层位置 |
| `template` | GUI 采集牌面与数字模板，存到 `templates/` |
| `status` | 查看当前剩余牌统计 |
| `mark 3 3 小王` | 手动记录已出牌 |
| `unmark 3` | 撤销手动/自动记录的某点数 |
| `reset` | 清空记牌状态与对局记录 |

## 配置文件（config.yaml）

`config.yaml` 是**本机配置**（窗口位置、截图区域、模板阈值、浮层位置等），已加入 `.gitignore`，不随仓库分发。首次执行 `calibrate --title` 与 `pick` 后会自动生成本机版本；下面是它的完整示例：

```yaml
window:
  title: 欢乐          # 游戏窗口标题（calibrate --title 会写入）
capture:               # 截图区域，屏幕像素；run 按这个区域截图
  x: 0
  y: 0
  width: 1920
  height: 1080
monitor:
  interval: 0.2        # 监控间隔（秒）
  confirm_frames: 2    # 早期监控模块使用，当前 run 不读
overlay:               # 记牌器浮层
  enabled: true
  left: 0.02           # 示例值：位置与大小都是相对 capture 区域的比例，由 pick 或拖动写入
  top: 0.55
  width: 0.34
  height: 0.30
  font_size: 10
matcher:
  templates_dir: templates
  threshold: 0.8       # 模板匹配阈值，漏识别时优先怀疑模板/缩放而不是直接下调
  nms_iou: 0.3
  scales:              # 多尺度档位，由使用者自己维护
  - 0.5
  - 0.65
  - 0.9
  - 1.0
  - 1.1
  - 1.2
regions:               # 各识别区域，相对截图区域的比例，pick 会写入
  my_hand:     {left: 0.17, top: 0.73, width: 0.64, height: 0.11}   # 我的手牌区
  plays_left:  {left: 0.24, top: 0.41, width: 0.25, height: 0.09}   # 左边出牌区
  plays_right: {left: 0.48, top: 0.41, width: 0.28, height: 0.09}   # 右边出牌区
  bottom:      {left: 0.46, top: 0.07, width: 0.07, height: 0.08}   # 底牌区
  dizhu_left:  {left: 0.19, top: 0.48, width: 0.03, height: 0.06}   # 左边剩余张数（识别 17/20）
  dizhu_right: {left: 0.78, top: 0.48, width: 0.03, height: 0.06}   # 右边剩余张数
state:
  file: state.json
```

上面所有数值都只是示例，实际值请用 `calibrate` 与 `pick` 生成。浮层位置除了 `pick`，也可以在 `run` 时**直接用鼠标拖动**表格，松手会把新的 `left` / `top` 写回 `config.yaml`。

## 识别口径

- **地主判定**：左右两个剩余张数区识别到 `20` 为地主、`17` 为农民；自己按手牌张数判断。判定后写入 `state.json` 的 `dizhu`，不逐帧重判
- **底牌**：地主确定时识别一次底牌区 3 张，之后**不再**对底牌区做模板匹配；地主打出后按点数扣减，由程序给对应底牌画删除线
- **出牌累计**：按左/右出牌区分别累计——出牌区清空（换手）后整手累加；同一手内只累加相对上一帧新增的点数
- **对手剩余** = 该点数总张数 − 我初始手牌 − 对手已出
- **余牌预测**：某格显示 `张数x概率码`（如 `2x7` = 2 张、约 70%）；概率 ≤ 50% 显示 `x`；该点数已无剩余显示 `-`
- **花色**不参与识别，统计以点数为单位（普通牌每种 4 张，大小王各 1 张）

## 画面浮层

`run` 时在游戏画面上叠一张浅底表格：

- 窗口无边框、置顶，背景透明（只保留表格与文字），表格外区域鼠标可穿透
- 文字默认黑色；「对手剩余」整行与余牌预测中概率码 > 5（>50%）的格子显示红色
- 列宽按文字实测宽度分配，装不下时自动缩小字号，保证边框包住所有文字
- 浮层画在截图区域之内：**不要摆在我的手牌区 / 左右出牌区 / 底牌区上**，否则数字会进入截图干扰模板匹配

## 说明与已知限制

- 识别效果依赖模板采集质量：模板应只框点数一块、尺寸与正常牌一致；某点数漏识别时先核对模板尺寸与命中的缩放档位，再考虑调整 `threshold`
- 手牌重叠、动画飞牌可能造成个别牌漏识别，可用 `mark` / `unmark` 纠正
- 出牌动画逐张落下时，一手牌可能被拆成两条对局记录（时序现象，不影响总量统计）
- 监控时游戏窗口需可见、不被其他窗口遮挡
- 浮层与窗口定位仅支持 Windows

## 项目结构

```
main.py                 CLI 入口（run / calibrate / pick / template / status / mark / unmark / reset）
card_counter/
  capture.py            窗口定位、截图、后台抓图线程
  matcher.py            模板匹配（多尺度 + NMS）
  regions.py            识别区域定义、裁剪与 GUI 框选
  deck.py               牌堆模型与剩余牌统计
  display.py            记牌器行数据与终端表格
  overlay.py            画面浮层（tkinter 透明置顶表格）
  config.py             配置加载/合并/保存
  state.py              状态持久化
tests/                  早期单元测试（test_monitor 针对已不参与主流程的 monitor/recognizer）
templates/              牌面与数字模板（本机用 template 采集，已 gitignore）
config.yaml             本机配置（已 gitignore，不随仓库分发）
state.json              对局状态与记录（已 gitignore）
```

## 测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

注意：`card_counter/monitor.py`、`card_counter/recognizer.py` 是早期 OCR 方案留下的模块，当前 `run` 不再使用，仅 `tests/test_monitor.py` 还在引用。
