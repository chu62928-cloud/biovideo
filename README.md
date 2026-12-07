# BioVideoAgent V6.6

面向生物科普和高中生物备课的教学视频生成系统。项目同时关注科学准确性、前后逻辑、图文对应和动作表现力。Manim 用于需要精确几何关系的机制图，万相用于表现生物体的自然形态与连续运动。当前暂定版本采用 V6.6.6 源码（提交 `f6b941c`）。输入教学问题后，系统检索教材、核验事实、生成分镜，按镜头选择程序化动画或生成式视频，并对成片做独立审核。

- **编排与检索**　自研 Python 编排器管理模型调用预算和任务状态。检索、事实起草与独立复核分步执行，证据缺口可触发查询改写、来源切换或局部修订。[主流程](Code2Video/src/biology_expert/product_v6.py) · [检索与事实核验](Code2Video/src/biology_expert/v6_research.py)
- **分镜与渲染**　用声明式图表中间表示描述对象、运动和标注，编译为 Manim 动画。自然形态镜头可选万相生成。[图表编译器](Code2Video/src/biology_expert/diagram_compiler.py) · [万相适配器](Code2Video/src/biology_expert/wan_visual_engine.py)
- **审核与返工**　程序检查解码、运动、布局及指定几何关系，视觉模型根据实帧审核。局部修订后重新渲染，核验目标缺陷和已通过项，再提交工作版本。[成片审核](Code2Video/src/biology_expert/scene_critic.py) · [状态保存](Code2Video/src/biology_expert/v6_state.py)

## 查看本版示例

吸气首镜长 6 秒。实验人员先重建共享轮廓，随后模型根据教材对照审核修订膈肌连接段。修订后的 180 帧均通过指定位置关系检查。交付包保存了两次候选的结果、无字幕盲审、模型调用记录和历史回归日志（436 项通过）。教材配图取自 OpenStax《Biology 2e》图 39.16，原图来源见教材页面的图注。[教材原页](https://openstax.org/books/biology-2e/pages/39-3-breathing)

[观看最终镜头](deliveries/v6.6.6/自动局部返工/scene.mp4) · [修订前后对照](deliveries/v6.6.6/自动局部返工/contact_sheet_repair.jpg) · [完整修复记录](deliveries/v6.6.6/自动局部返工/修复记录.md)

## 开发目录

业务代码沿用 Code2Video 的目录结构。生成、检索和审核模块在 `Code2Video/src/biology_expert/`，实验脚本在 `Code2Video/experiments/`。服务器上的开发仓库为 `/root/autodl-tmp/code2biovideo/BioVideo`，任务输出放在同级 `runs/<任务名>/`。开发分支是 `development/live-evidence`，暂定发布版可通过标签 `v6.6` 查看。

## 运行入口

本地开发分支增加按需求搜索的机构网页与文献来源。V6 会用模型生成英文检索式，打开来源正文，再独立审核事实。对状态转换镜头，参考图按阶段选择，缺图时保留缺口。[服务器真实取证记录](Code2Video/experiments/phase_references/chinese_monarch_initial.json) · [按阶段下载复测](Code2Video/experiments/phase_references/dynamic_nps_result.json) · [前沿技术与后续对照实验](docs/分镜取证前沿技术与实验.md)

开发分支增加了基于 LangGraph 和 SQLite 的成片教师复核命令。在 `Code2Video/` 安装 `python -m pip install -r requirements-review.txt`，执行 `python review_lesson.py <已通过自动验收的任务目录>` 打开复核。观看输出路径对应的视频后，以相同目录执行 `python review_lesson.py <任务目录> --sha256 <上步返回的摘要> --decision accept`。退修使用 `--decision revise --note "镜头编号和修改意见"`。再次运行第一条复核命令可以读取决定。请使用可写的任务目录，审核记录保存在该目录的 SQLite 文件中。

配置项目使用的 Linux 渲染沙箱、Manim、FFmpeg 和模型服务后，从 `Code2Video/` 运行命令行。任务目录保存检查点、逐镜候选和审核结果。`--resume` 可用同一目录续跑。

```bash
python generate_biology_video.py --engine v6 --request "Explain how the diaphragm moves during inhalation." --duration 24 --output outputs/breathing
```

本项目沿用 Show Lab 的 Code2Video，基础提交为 `6375092`。[上游项目及许可](https://github.com/showlab/Code2Video/tree/637509294e936b231d220bb555cf74eeedcb9dfd)
