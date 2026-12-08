# 项目约定

## 长期架构约定

涉及编排、审核、返修和原型接入时，先阅读 docs/ARCHITECTURE_HARNESS.md，遵守禁止回退清单。接口变化同步更新架构文档，每次架构改动同步更新 PROJECT_MEMORY.md。

视频交付沿用 Code2Video 的英文格式。即使需求以中文提出，片内标题、标签、图例和字幕也使用英文，除非用户明确指定其他输出语言。

生产修改必须采用可跨知识点复用的架构。将具体现象、物种、教材表述和预期结果放在输入、证据或评测样例中；生成、检索、路由与审核按可观察状态、来源及通用约束工作。保留 Manim 程序动画与万相自然动作两条生成路径。

当前仓库根目录直接提供 src、tests、experiments 和 results。旧记录中的 Code2Video/ 前缀对应整理前的目录。

- 使用中文说明，专有名词必要时附英文。
- 本轮结果已冻结；后续操作先阅读 PROJECT_MEMORY.md，并以服务器文件和日志验证状态。
- 继续实验使用新输出目录；保留模型原始响应、失败与代码历史。

# Project Instructions

<!-- maintain-project-memory:start -->
## Project continuity

- At the start of a task, read `PROJECT_MEMORY.md` before planning or changing files.
- Treat its status as a handoff snapshot: verify important files, Git state, tests, artifacts, and external jobs before relying on them.
- Update `PROJECT_MEMORY.md` after material milestones, decisions, failures, or background-job transitions, and before a long-session handoff.
- Keep verified results separate from pending plans. Preserve frozen protocols, data splits, and explicit invariants.
- Never write passwords, tokens, private keys, cookies, or credential-bearing URLs into project memory.
<!-- maintain-project-memory:end -->

## 服务器开发

在 motion-data 上，项目的固定 Git 工作区是 `/root/autodl-tmp/code2biovideo/BioVideo`。代码沿用本仓库的 Code2Video 目录结构，版本通过 Git 分支、提交和标签定位。运行输出写入同级 `runs/<任务名>/`。服务器根目录的 README.md 记录环境、旧服务和历史归档的位置。
