# 斗地主记牌器

命令行工具，通过**连续截图 + OCR 文字识别**自动记录已出的牌，实时统计剩余牌。

## 功能

- 剩余牌统计：按点数（3~A、2、小王、大王）显示已出 / 剩余张数，并列出已出完的点数
- 连续自动监控：定时抓取游戏画面，OCR 识别牌桌新出的牌并自动记入
- 帧差去重：新牌需连续出现若干帧才确认，减少画面闪烁导致的误判
- 手动兜底：`mark` / `unmark` 可随时纠正 OCR 识别结果
- 状态持久化：记牌进度保存到 `state.json`，中断后可继续

## 环境要求

- Windows + Python 3.13（推荐），或 Python 3.10+
- 首次运行会使用随包自带的 OCR 模型，无需额外下载

## 安装

```bat
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
```

## 使用

```bat
:: 1. 校准：列出所有窗口，找到你的游戏窗口标题
.venv\Scripts\python.exe main.py calibrate --list

:: 2. 按标题定位游戏窗口并预览 OCR 效果
.venv\Scripts\python.exe main.py calibrate --title 欢乐

::    也可手动框选牌桌区域（屏幕坐标 X Y 宽 高）
.venv\Scripts\python.exe main.py calibrate --region 100 200 400 300

:: 3. 开始连续监控（Ctrl+C 停止）
.venv\Scripts\python.exe main.py run

:: 查看当前剩余牌
.venv\Scripts\python.exe main.py status

:: 手动记录/撤销出牌、重置
.venv\Scripts\python.exe main.py mark 3 3 小王
.venv\Scripts\python.exe main.py unmark 3
.venv\Scripts\python.exe main.py reset
```

## 校准建议

识别效果高度依赖你所玩客户端牌面的清晰度与区域选择：

1. 用 `calibrate --title <窗口标题>` 定位游戏窗口，会生成两张图：
   - `capture_preview.png`：实际截图
   - `ocr_preview.png`：OCR 标注框（绿色=置信度达标，红色=低于阈值）
2. 若整窗识别有干扰，用 `calibrate --region X Y W H` 只框选**牌桌出牌区**。
3. 在 `config.yaml` 中可调整：
   - `monitor.interval`：监控间隔（秒）
   - `monitor.confirm_frames`：新牌确认帧数
   - `ocr.scale`：放大倍数（小字可调大）
   - `ocr.threshold`：置信度阈值（0~1，越低越宽松）

## 说明与已知限制

- OCR 对画质敏感：模糊、遮挡、特殊牌面样式可能漏识别或误识别（例如 `Q` 可能被读成 `0`），请结合 `mark`/`unmark` 手动纠正。
- 花色不参与识别，统计以点数为单位（普通牌每种 4 张，大小王各 1 张）。
- 裸「王」字无法区分大小王，默认按小王处理，可手动纠正。
- 监控时需要游戏窗口可见（不被其他窗口遮挡）。

## 项目结构

```
main.py                 CLI 入口
card_counter/
  deck.py               牌堆模型与剩余牌统计
  capture.py            窗口定位与截图
  recognizer.py         OCR 识别与点数解析
  monitor.py            连续监控与帧差去重
  display.py            终端展示
  config.py             配置加载
  state.py              状态持久化
tests/                  单元测试
config.yaml             配置文件
```

## 测试

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
