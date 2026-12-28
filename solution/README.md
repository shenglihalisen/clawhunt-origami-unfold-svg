# solution/ — 参考成品（折纸展开 · SVG 与动画）

零依赖静态站：原生 HTML + CSS + JavaScript + 内联 SVG（无 npm、无构建、无 CDN、无外链字体/图片）。全部画面由**同一个时间 `t`** 驱动：`stateOf(t)` 是纯函数，`apply(t)` 把状态写到 SVG 多边形与折痕属性；播放只是让 `t` 前进。

## 启动

```sh
cd solution
python -m http.server 8080
# 打开 http://127.0.0.1:8080/
```

`file://` 双击 `index.html` 也可用。

URL 参数：`?t=1950` 定格在 1950 ms（不自动播放）；`?clean=1` 隐藏控制条（参考帧即该模式）；`?diag=1` 输出隐藏 `#diag` 诊断 JSON。

## 文件与职责

| 文件 | 职责 |
|---|---|
| `index.html` | 960×540 SVG 舞台（渐变背景、柔光晕、固定底菱形 `#base`、四片折页 `#flap-*`、四条虚线折痕 `#crease-*`、标题/阶段/说明文字）+ 底部控制条 |
| `styles.css` | 视觉 token、SVG 等比缩放、`body.clean` 隐藏控制条、720px 以下控制条适配 |
| `motion.js` | `stateOf(t)` 四段正交投影折纸公式 → `apply(t)` 写 SVG 属性；`hash()` 聚合 FNV-1a；毫秒时钟（rAF × speed）；播放/暂停/重播/倍速/滑杆/键盘/URL 参数；`window.__origami` 调试接口；`?diag=1` 诊断块 |

## R1–R11 需求 → 实现位置

| 需求 | 实现位置 |
|---|---|
| R1 舞台与静态版式 | `index.html` `#scene`（960×540）+ `#base` + `#flap-*` + `#crease-*`；`styles.css` `.stage-wrap` / `.scene` |
| R2 左上折页展开 S1 | `motion.js` `FLAPS.tl`、`stateOf()` 中 `p/theta/cos/corner/shade/color`；`apply()` 写 `#flap-tl` 的 `points`/`fill` 与 `#crease-tl` 的 `opacity` |
| R3 右上折页展开 S2 | `FLAPS.tr`（900–2200 ms），同公式 |
| R4 右下折页展开 S3 | `FLAPS.br`（1800–3100 ms），同公式 |
| R5 左下折页展开 S4 | `FLAPS.bl`（2700–4000 ms）；`stateOf().stage` 四阶段文字；末帧底菱形 + 四角三角形平铺为正方形 |
| R6 播放控件 | `motion.js` `play()/pause()/toggle()/replay()/setSpeed()`、`tick()`（rAF，`dt` 上限 250 ms 防挂起跳变）、`syncPlayBtn()/syncSpeeds()`（`aria-pressed`） |
| R7 时间轴与定格 | `#scrub` `input` → `pause(); setT(v)`；`apply()` 同步 `#timecode`（`(t/1000).toFixed(3)+"s"`）；`boot()` 解析 `?t=`、`?clean=1`；`keydown` 处理 Space / ← / → / R / S |
| R8 确定性 | `stateOf` 无随机数与时钟依赖；同一 `t` 输出完全相同的 `points`/`fill`/`opacity` 字符串；`hash()` 41 采样点 FNV-1a 与 Python 独立复算一致 |
| R9 环境与约束 | 仅系统字体栈；无外部资源引用；无 CSS `@keyframes` 主时钟 |
| R10 交付结构 | 本仓库含 `task/brief.md`、`inputs/`、`solution/`、`rubric.md`、`tools/`、`evidence/`、`verification-evidence.json`、`PROVENANCE.md`、`LICENSE`、双语 `README.md` |
| R11 验收与修订 | `python tools/verify.py` 一键复现全部断言 |

## 验证

```sh
python tools/verify.py
```

脚本以本目录为 docroot 在 `127.0.0.1:8098` 起静态服务，用无头 Chromium 经 CDP 固定 960×540 参考视口：对 7 个关键帧校验 `window.__origami.stateOf(t)`、SVG `points` 与折痕 opacity，并与 `inputs/design/frames/` 逐像素比对；验证 `t=1950` 两次加载截图 SHA-256 相同且聚合哈希与 Python 一致；在真实页面点击播放/暂停、切 0.25×、拖动滑杆到 1830、点重播、按 Space/ArrowRight、统计 1 秒 rAF 帧数；最后在 390 / 768 / 1440 三档视口检查无横向溢出并保存截图。结果写入仓库根 `verification-evidence.json`。
