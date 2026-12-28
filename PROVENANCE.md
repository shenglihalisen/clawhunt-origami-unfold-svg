# 来源与授权（Provenance & Licensing）

本题包内**所有文件均为本单原创或由本仓库脚本生成**，不含任何第三方素材、第三方代码、第三方字体、真实品牌或个人数据。整体 MIT 许可（见 `LICENSE`），明确允许用于 AI 模型的训练、评测与改写加工。

| 文件 / 目录 | 来源 | 许可证 | 可用于训练 / 评测 / 改写 |
|---|---|---|---|
| `task/brief.md`、`inputs/design/motion-spec.md`、`inputs/tokens.json`、`rubric.md`、`README.md`、`PROVENANCE.md`、`solution/README.md` | 本单原创撰写 | MIT | 是 |
| `inputs/design/frames/t_0000.png` … `t_4000.png`（7 张）、`inputs/design/poster.png` | 由 `tools/capture_frames.py` 驱动本仓库 `solution/` 在 `?clean=1&t=T` 下截图生成（960×540，Chromium 无头，deviceScaleFactor=1），可重跑复现 | MIT | 是 |
| `solution/index.html`、`styles.css`、`motion.js` | 本单原创手写；图形全部为内联 SVG；无动画库、无位图、无外链 | MIT | 是 |
| `evidence/shot_390.png`、`shot_768.png`、`shot_1440.png` | `tools/verify.py` 生成 | MIT | 是 |
| `tools/capture_frames.py`、`tools/verify.py` | 本单原创；仅 Python 标准库（`verify.py` 另用 Pillow 做像素差、websocket-client 做 CDP 驱动） | MIT | 是 |

## 明确不存在的内容

- 无外部网络请求：`solution/` 下 `html / js / css` 不含外部 `http(s)://` 资源引用（仅 SVG 规范必需的 `xmlns="http://www.w3.org/2000/svg"` 命名空间 URI，不发起网络请求；静态扫描与运行时 `performance` 检查双重确认）。
- 无第三方库 / 框架 / 字体文件：字体使用系统字体栈（不打包 webfont）；几何全部由内联 SVG 多边形与折痕线绘制。
- 无位图、音频、视频素材（除由本仓库截图生成的参考帧与验算截图）。
- 无真实品牌、商标与个人数据；「折纸展开」几何与文案均为本单原创。

## 许可摘要（MIT）

允许免费使用、复制、修改、合并、发布、分发、再许可及销售副本，须保留版权与许可声明。软件按「原样」提供，不附带任何担保。
