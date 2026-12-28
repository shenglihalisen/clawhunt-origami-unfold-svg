# 验收 rubric（可判定 是 / 否）

> 一键复现：`python tools/verify.py`（以 `solution/` 为 docroot 起 `http://127.0.0.1:8098`，无头 Chromium 经 CDP 固定 960×540 参考视口；对 7 个关键帧做「几何状态 + DOM 属性 + 截图逐像素」三重比对，并在真实页面上做播放/暂停/速度/拖动/键盘/帧率断言与 390/768/1440 三档视口截图）。末行 `ALL CHECKS PASSED (n/n)` 即全部通过。
> 参考帧可由 `python tools/capture_frames.py` 重拍（同机同浏览器下应逐字节一致或相似度 ≥ 0.999）。
> 复现环境：Python 3.10+（标准库 + Pillow + websocket-client），Chromium 内核浏览器（Edge / Chrome）。

## 一、视觉（Visual）

| 编号 | 达标条件（是 / 否） | 复核方法 / 期望 |
|---|---|---|
| V1 | 静态版式完整：深蓝渐变背景 + 柔光晕；固定底菱形 `#base`；四片折页 `#flap-tl/tr/br/bl`；四条虚线折痕 `#crease-*`；顶部 `ORIGAMI · SVG UNFOLD`、阶段文字、底部说明 | 目检 `inputs/design/frames/t_4000.png`（或 `?clean=1&t=4000` 截图）；元素齐全、无重叠、无溢出裁切 |
| V2 | 色彩与 token 一致：背景 `#101a2b→#1b2b45`、纸面基色 `rgb(246,239,226)`、折痕 `#8a7660`、描边 `#c9b99c`、强调 `#e7a45c` | 核对 `inputs/tokens.json` 与 `#base` / `#crease-*` / `#paper` 属性；明暗按 `0.68+0.32|cos|` 缩放 |
| V3 | 几何细节：纸面正方形 320×320 位于 `(320,110)`；底菱形面积 51200 px²；四片折页在末帧平铺四角，折痕虚线完整显现 | DOM `#flap-*` `points` 与独立复算精确相等；面积守恒 `51200 + Σarea(flaps) = 102400` |
| V4 | 响应式缩放：390 / 768 / 1440 三档宽度下舞台等比缩放、无横向滚动条、控制条不溢出视口 | `evidence/shot_390.png` `shot_768.png` `shot_1440.png`；三档 `scrollWidth <= innerWidth` 为真 |
| V5 | 关键帧逐像素一致：7 个关键时间点在 `?clean=1` 下的截图与 `inputs/design/frames/t_XXXX.png` 相似度 ≥ 0.985（不匹配像素 ≤ 1.5%，阈值：通道差 > 12/255） | verify `frames` 段；实测 7 帧均为 1.00000 |

## 二、功能（Functional）

| 编号 | 达标条件（是 / 否） | 复核方法 / 期望 |
|---|---|---|
| F1 | 播放 / 暂停：点击播放后 `t` 随真实时间推进（≈ 经过毫秒数），再点暂停 `t` 冻结且不再变化；到 4000 ms 自动停 | 播放 0.7 s 后 `t ∈ [180, 950]`；暂停 0.35 s 前后 `t` 相等（verify `play_pause`） |
| F2 | 速度三档：`0.25× / 0.5× / 1×` 可切换（`aria-pressed` 同步，默认 `1×`）；0.25× 播放 0.8 s 推进量 ≤ 1× 同窗口推进量的 60% | verify `speed_025`：0.25× 推进 ≤ 0.6×1× 参考量 |
| F3 | 时间轴滑杆：设到 1830 后立即定格，时间码显示 `1.830s`，`#flap-tl` 的 `points` 与 `stateOf(1830)` 一致；拖到 0 或 4000 也成立 | `interaction.scrub`：`timecode === "1.830s"`、`t === 1830`、`points` 相等 |
| F4 | 重播：点击重播后回到 `t = 0` 并开始播放 | 重播 0.15 s 后 `t ∈ [0, 400)` |
| F5 | 键盘：`Space` 切换播放/暂停；`←/→` 步进 ∓100 ms；`R` 重播；`S` 切慢放 | 派发 `Space` 后 `isPlaying()` 由 `false → true → false`；`ArrowRight` 后 `t === 100` |
| F6 | URL 参数：`?t=1950` 打开即定格且不自动播放；`?clean=1` 隐藏控制条；默认加载停在 `t = 0` 暂停 | `?clean=1&diag=1&t=1950` → `clean=true`、`t=1950`、`playing=false`；默认页 `t=0`、`isPlaying()=false` |

## 三、定量（Quantitative）

全部由 `tools/verify.py` 用 Python 独立复算折痕几何（镜像 `stateOf(t)` 公式）并与页面 `window.__origami.stateOf(t)` 及 SVG DOM 属性逐项比对。

| 编号 | 达标条件（是 / 否） | 期望值（实测） |
|---|---|---|
| Q1 | 7 个关键帧四片折页状态数值正确（容差 ±1e-6） | `t=0`：四角点均 `(480,270)`、`shade 0.68`、`cos −1`；`t=4000`：四角点 `(320,110)/(640,110)/(640,430)/(320,430)`、`shade 1.0`、`cos 1`、折痕 opacity `0.9` |
| Q2 | DOM `points` 与独立复算数值相等（±0.011，SVG 会省略尾随零）；折痕 opacity 容差 ±0.001 | 7 帧 × 4 折页全部相等 |
| Q3 | 面积守恒与平铺验证 | `t=0` 四片面积和 `51200 px²`；`t=4000` 四片面积和 + 底菱形 `51200 px²` = `102400 px²` |
| Q4 | 确定性：同一 `t = 1950` 两次独立加载截图 **SHA-256 完全相同**；聚合哈希 JS 与 Python 一致 | verify `determinism` 两项哈希相等；`agg_hash = 07f47827` |
| Q5 | 关键帧相似度：7 帧均 ≥ 0.985 | 实测全部 1.00000（见 `verification-evidence.json` `frames` 段） |
| Q6 | 工程一致性：`DURATION === 4000`；`solution/` 无外部 `http(s)://` 引用（SVG `xmlns` 命名空间除外）；页面 `console error == 0`、外部请求主机 `== 0`；播放时帧率 ≥ 30 fps；`python tools/verify.py` 末行 `ALL CHECKS PASSED` | 实测 58.9 fps；`ALL CHECKS PASSED (304/304)` |

## 四、反向检查（空壳 / 错误实现必须不通过）

- 用 CSS `@keyframes` 播放而不实现 `apply(t)` → `?t=1830` 定格失败，F3 / F6 失败。
- 省略固定底菱形 `#base` → `t=4000` 中央出现菱形空洞，V5 `t4000` 帧与 Q3 面积守恒失败。
- 折页角点用线性插值而非 `cos(π(1−p))` 正交投影 → Q1 的 `cos/theta/corner` 与 V5 中间关键帧不匹配。
- 明暗不含 `|cos|` 因子 → V5 中间帧与 Q1 `shade/color` 失败。
- 播放推进不看倍速（速度按钮只改文案）→ F2 的 0.25× 推进量断言失败。
- 用 `Math.random()` / `Date.now()` 参与画面 → Q4 两次加载哈希不同。

## 五、修订边界

- 价格覆盖：全部交付物 + 3 轮修订 + 验收答疑。
- 不计为缺陷：不同浏览器/操作系统字体渲染差异（以参考帧生成机器的 Chromium 为准，跨机允许相似度口径 0.985）；未在 brief 中要求的额外动效或页面。
