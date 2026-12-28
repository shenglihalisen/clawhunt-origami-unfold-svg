# 折纸展开 — Visual Coding 题包（SVG 与动画 · 折纸展开 · 中等）

一道完整的 Visual Coding 创意编程评测题：给定 7 张关键帧参考图（960×540）、一份动效规格书（四段交叠时序 + 正交投影折纸公式 + 容差）与设计 token，要求用原生 SVG/DOM + 统一时间轴复刻一段 4 秒折纸展开动画（四角折页依次展开为完整正方形，保留虚线折痕），并实现可定格到任意毫秒的播放控制。

四部分齐全：**原始需求**（`task/brief.md`）· **输入素材**（`inputs/`）· **参考成品**（`solution/`）· **验收 rubric**（`rubric.md`）。编号 #02048，场景「SVG 与动画 · 折纸展开 · 中等」。

## 验收标准 → 文件映射

| 验收标准 | 对应文件 | 说明 |
|---|---|---|
| 1. 四部分齐全，放一个仓库 | `task/brief.md` · `inputs/` · `solution/` · `rubric.md` | 本 README 顶部即入口 |
| 2. 参考成品干净环境可启动运行、与需求逐条对应 | `solution/index.html` + `motion.js` + `styles.css` + `solution/README.md` 的 R1–R11 对照表 | 零依赖静态页：`python -m http.server 8080 --directory solution`，或 `file://` 直接打开 |
| 3. rubric 对视觉 / 功能 / 定量各有可判定条件 | `rubric.md` | 视觉 V1–V5、功能 F1–F6、定量 Q1–Q6，全部「是 / 否」+ 复核方法 + 期望值 + 反向检查 |
| 4. 素材来源与授权（覆盖训练并允许改写） | `PROVENANCE.md` · `LICENSE` | 全部自建/自生成（参考帧由参考成品实拍，脚本可重跑）；MIT；逐文件来源表 |
| 5. 属指定场景与题型、不与其他单重复 | `task/brief.md` 第 1 行 · 本 README | 「折纸展开」四角正交投影几何与四段交叠时序为本单原创；编号 #02048 |

## 目录结构

```
origami-unfold-svg/
├─ README.md                       本文件（中英双语）
├─ task/brief.md                   原始需求 R1–R11，三轮演进（v1 版式+首段 / v2 四段交叠 / v3 控件+确定性+交付）
├─ inputs/
│  ├─ design/frames/t_0000.png … t_4000.png   7 张关键帧参考图（960×540，?clean=1 实拍）
│  ├─ design/poster.png            终帧海报（= t_4000）
│  ├─ design/motion-spec.md        四段时序、正交投影公式、缓动函数、容差、比对口径
│  └─ tokens.json                  颜色 / 几何 / 折页区间 / 缓动 / 哈希参数
├─ solution/                       零依赖参考成品
│  ├─ index.html                   960×540 SVG 舞台（底菱形、四片折页、四条折痕）+ 控制条
│  ├─ styles.css                   视觉 token、响应式缩放、clean 模式
│  ├─ motion.js                    stateOf(t) 四段公式 → apply(t)；rAF 时钟、倍速、滑杆、键盘、?t=、诊断块
│  └─ README.md                    R1–R11 需求 → 实现位置对照 + 启动说明
├─ tools/
│  ├─ capture_frames.py            从 solution 重拍 7 张参考帧（CDP，960×540）
│  └─ verify.py                    验收脚本（独立几何复算 + 关键帧属性/像素比对 + 交互/帧率 + 三档视口）
├─ evidence/                       截图（390 / 768 / 1440）与 7 张验算截图
├─ rubric.md                       评分器（V / F / Q 三表 + 反向检查）
├─ PROVENANCE.md · LICENSE         来源、授权、MIT
└─ verification-evidence.json      自动验收实测输出
```

## 启动（参考成品）

```sh
cd solution
python -m http.server 8080
# 打开 http://127.0.0.1:8080/        默认 t=0 暂停，点「▶ 播放」
```

也可双击 `solution/index.html`。URL 参数：`?t=1950` 定格；`?clean=1` 隐藏控制条；`?diag=1` 输出诊断 JSON。

## 验收（一键复现）

```sh
python tools/verify.py          # 全量：布局 + 几何 + 7 关键帧（状态/属性/像素）+ 确定性 + 交互/帧率 + 三档视口
python tools/verify.py --layout # 只检查必需路径
python tools/capture_frames.py  # 可选：重拍参考帧
```

依赖：Python 3.10+、`pillow`、`websocket-client`、本机 Chromium 内核浏览器（Edge / Chrome，可用 `VERIFY_BROWSER` 指定路径）。
成功时末行打印 `ALL CHECKS PASSED (n/n)`，并覆盖写入 `verification-evidence.json`。

最近一次结果：**304 / 304 通过**（见 `verification-evidence.json` 的 `summary` 字段）。

## 关键实测数字

| 项 | 实测 |
|---|---|
| 总时长 / 四段区间 | 4000 ms；0–1300 / 900–2200 / 1800–3100 / 2700–4000（交叠） |
| 面积守恒 | `t=0` 四片面积和 51200 px²；`t=4000` 底菱形 51200 + 四片 51200 = 102400 px²（完整正方形） |
| 关键帧相似度（7 帧） | 全部 1.00000（阈值 ≥ 0.985） |
| 确定性（t=1950 两次加载截图） | SHA-256 完全相同；聚合哈希 `07f47827`（JS 与 Python 独立复算一致） |
| 帧率（无头软件渲染） | 58.9 fps（阈值 ≥ 30） |
| 三档视口 | 390 / 768 / 1440 均无横向溢出 |

---

# Origami Unfold — Visual Coding Task Package (SVG & Animation · Origami Unfold · Medium)

A complete Visual Coding evaluation task: 7 reference keyframes (960×540), a motion specification (four overlapping segments, orthographic fold projection, tolerances), and design tokens. The solver reproduces a 4-second SVG origami unfold with vanilla HTML/CSS/JS and provides playback controls that freeze at any millisecond.

All four required parts are included: **brief** (`task/brief.md`), **inputs** (`inputs/`), **reference solution** (`solution/`), and **rubric** (`rubric.md`). Order #02048, scenario "SVG & Animation · Origami Unfold · Medium".

## Quick Start

```sh
cd solution && python -m http.server 8080
# http://127.0.0.1:8080/  (t=0 paused; press Play)
```

Reproduce acceptance evidence with `python tools/verify.py` (pure-Python geometry recomputation + headless Chromium CDP assertions + pixel diffs + deterministic hash + 390/768/1440 viewport checks). Reference frames can be regenerated with `python tools/capture_frames.py`. All assets are self-authored and MIT-licensed (`PROVENANCE.md`), permitting AI training, evaluation, and derivative works.
