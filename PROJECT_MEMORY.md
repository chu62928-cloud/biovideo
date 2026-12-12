# 项目记忆

## 长期架构约定

视频交付沿用 Code2Video 的英文格式。即使需求以中文提出，片内标题、标签、图例和字幕也使用英文，除非用户明确指定其他输出语言。

生产修改必须采用可跨知识点复用的架构。将具体现象、物种、教材表述和预期结果放在输入、证据或评测样例中；生成、检索、路由与审核按可观察状态、来源及通用约束工作。保留 Manim 程序动画与万相自然动作两条生成路径。

当前仓库根目录直接提供 src、tests、experiments 和 results。旧记录中的 Code2Video/ 前缀对应整理前的目录。

## Last verified
2026-11-25，北京时间；SSH motion-data，当前V4.3.1 worktree。最新状态以本文件末尾V4.3.1条目与实验报告为准。

## Objective
V4.3.2验证冻结后科学智能体能否自主定位缺口、检索、局部修复、独立复核，无主题专用补丁。目标未完成。

## Current state
VERIFIED 2026-11-26：独立worktree biovideo-v4.3.2。93测试通过，正式冻结科学源码不变、历史文件不变。真实囊泡局部补丁完成Schema/精确引文/状态可达性PASS，独立科学REVISE后回滚。DeepSeek第三次补丁请求402 Insufficient Balance；DNA与有丝分裂后续新审核被网关停止。SCIENCE_PARTIALLY_VALIDATED，不能宣布稳定版。视觉规范与Wan文生dry-run已完成，付费视频0；Seedance未配置。

## Verified results and evidence
- 上游commit637509294e936b231d220bb555cf74eeedcb9dfd。
- V2路径experiments/biology_v2_section4/。pipeline_tests.json最终10/10通过、API0；历史Section3真实重放分离间距0.0→2.3125；8个原创独立SVG加载渲染通过。
- A0精确复制35.4秒；A1真实DeepSeek候选2通过工程门禁，26.866667秒；A2候选3通过，33.466667秒；全部可解码854x480/15FPS/无音轨。
- A3精确复制成功A2作为初始对照，但Qwen第1轮180秒超时。没有有效反馈、候选或新渲染，第二轮未运行；A3/video.mp4只是明确标注的初始复制，不是Critic改进。
- 新独立预算DeepSeek8/Qwen2/Wan1默认禁用；实际DeepSeek6次，输入62468/输出38899/合计101367词元；Qwen1次超时用量未知；Wan0，dry-run无HTTP/上传/视频任务。
- 原始A1/A2完整动画源代码分别与deepseek_02和deepseek_06响应逐字一致。基础设施观测器修正后无API重放，未手工改写动画；最终观测器复测的MP4与代码哈希均不变。
- 生物检查并未全部通过：两组下模板补缺DNA都向右出现，与该图极性约定不一致；A1新链与倾斜Y模板关系弱；A2叉拓扑仍不够清楚。建议继续Section4，暂不扩展六节。
- 文本未注册到几何监测器，标签重叠0不等于全部布局无问题。见manual_review_checklist.md及biological_checks.json。

## Decisions and invariants
保留所有旧历史与输入哈希，V2历史清单已逐一核验。仅成功完整渲染/解码/门禁才原子发布配对代码和视频；未知对象建议拒绝，AST只替换construct，禁止按视觉模型行号改任意代码。候选与成功视频代码区分。
src/biology_v2_pipeline.py和src/biology_runtime.py是V2入口；旧GridCodeModifier保留用于历史复现，旧脚本不自动获得V2事务保护。未增加新的完整动画手写代码作为Agent成果。
密钥在仓库外项目.env（600），不进入报告/代码/日志/交付包。普通UID62001、Landlock/seccomp禁网/限制文件，180秒渲染超时及资源限制。Wan必须ENABLE_WAN=1才允许任务。
旧45上限仅旧实验脚本，用户本次已授权独立8/2/1预算，不重置历史。API失败后停止新增请求，不能因未用满预算而继续请求。

## Important files and paths
实际项目/root/autodl-tmp/code2biovideo，兼容路径/autodl-tmp/code2biovideo。仓库Code2Video/，环境env/，TeX texlive/。
V2报告experiments/biology_v2_section4/RESULTS.md，metrics.json/csv、pipeline_tests.json、model_provenance.json、source_changes.patch、source_inventory.json、historical_inputs.json。
各组groups/*/generated_code.py为初始模型产物；rendered_code.py/video.mp4指向同一成功版本。A3 status.json明确Critic失败，即使存在A2复制的可播放视频。
机制specs/section4_mechanism.json，分镜specs/section4_storyboard_v2.json，8个SVG与asset_registry.json，comparisons按事件对齐。
过去基线仍在biology_baseline/与qwen4_critic/，原版完整DNA成片仍保留。

## External systems and background jobs
VERIFIED：两轮续跑脚本与打包脚本均结束，没有后台任务。原始Qwen180秒超时仍保留作历史，用量未知；随后重试和此次第二轮评价均成功。Wan继续禁用且未调用。本地两轮交付MP4的SHA-256已与服务器一致。

## Immediate continuation
本次V3已完成，无后台运行任务。先读experiments/biology_expert_v3/RESULTS.md、metrics.json、reviews/video/final_retry_review.json。若后续继续，优先处理真实复制叉拓扑与缺口/切口几何；聚合酶亚型根因不能仅信模型归为脚本。候选未批准，不自动发布整片。DeepSeek8/8；Qwen已用3/4（用户额外2中用1），保留账本，不擅自重置。原Qwen输出截断已经确认并通过V3专用JSON/思考预算适配恢复，不能再说接口不可用。

## Blockers and unknowns
当前交付无阻塞，真实两轮视频已完成。最终视频仍有标签压线、端点标识/复制叉拓扑与连接酶接触待复核；工程门禁不能证明科学教学质量。第一次Qwen超时原因与计费用量未知。最新用量与已完成状态见两轮续跑报告，旧A3超时条目仅作历史。

## Update history
2026-11-23：DeepSeek替代基线完成；Qwen Critic旧实验出现按行修复失败并在旧45上限停止。
2026-11-23：V2修复事务/对象接口，10项回归，机制与8SVG，A0/A1/A2产物及A3超时失败记录、Wan dry-run、完整评价和交付均已保存。

## 用户要求的Qwen单次重试
原V2超时后用户明确要求再试一次。保持同一模型/提示词/完整视频/180秒超时，独立日志位于 /root/autodl-tmp/code2biovideo/Code2Video/experiments/biology_v2_section4/logs/qwen_retry_20261123_105828；结果见retry_report.json。未覆盖旧账本、未重渲染或修改动画。

## 用户授权的Qwen同输入重试最新结果
VERIFIED：2026-11-23同模型/URL/完整视频/提示词/10000输出上限/180秒超时重试成功，耗时131.618秒。请求ID 15e2fd60-6ab8-94d1-92c9-762aa1636317。输入20783、输出4878、合计25661词元（含思考3415）。
有效JSON含3个结构化对象问题，ID均真实存在：dna_polymerase_leading、dna_polymerase_lagging、new_leading_strand。尚未修改代码/视频，没有把反馈本身算作修复成功。
日志experiments/biology_v2_section4/logs/qwen_retry_20261123_105828/diagnostic_report.json与structured_feedback.json。
Qwen正式初次1+用户重试1=2次，原2次上限已用满；原超时用量未知，25661仅重试已知用量，不是完整总成本。DeepSeek仍6/8。
若用户要求继续，优先复用这份已验证反馈进行AST事务修复，避免再次调用Qwen。原正式RESULTS/metrics未被改写为成功，followup_qwen_status.json单独记录进展。上次超时原因尚未知，不能再把Qwen说成不可用。

## 2026-11-23 两轮Critic续跑已完成
第一轮复用上次Qwen成功反馈，DeepSeek真实修复并全渲染；第二轮将新第一轮视频送Qwen，再经DeepSeek修复全渲染。新增DeepSeek2/Qwen1，API重试0，新增61244词元。V2累计DeepSeek8次137532词元；Qwen3次已知50740词元，首次超时用量未知。第二次Coder错误返回完整模块，保留格式拒绝，只自动提取生成函数，非目标AST一致，无手写动画。两次渲染2/2成功；两轮均33.466667秒，最终视频SHA b67043cfabdb71d27aebdd5e31cd73644117419ebeecfb68d97f82bfe7b3cb0a。修复补缺方向已通过实际轨迹，布局仍有缺陷；没有第三次Critic对最终成片背书。续跑目录及REPORT_zh.md为最新证据，旧正式A3超时报告保留作历史，不能当作当前无视频。

## 2026-11-24 V3交付
src/biology_expert/与experiments/biology_expert_v3/：单一有界反应式Agent，12工具，证据检索/动态知识包/阶段审核/真实机制检查/最小AST返工/完整渲染/科学回滚/候选技能/CLI。历史冻结2451文件哈希无变化。DeepSeek8次62277词元，Qwen3次123413词元，合计185690；其中一次Qwen输出截断仍有已知44275词元。新增授权重试1次有效，方向PASS但整节REVISE，无科学批准视频。两次Coder生成仅第二次保存响应作格式重放，无手写动画。完整报告记录局限与失败。所有结果服务器保留，只下载交付件。

## 2026-11-24 V4已执行
通用src/scientific_scene实现，27/27离线测试；A1/A2实际生成渲染，A3两轮真实返工未获联合批准并回滚，B1实际13秒视频科学REVISE。DeepSeek10/10、Qwen3/3已用满，不追加调用。报告experiments/scientific_scene_v4/RESULTS.md，metrics.json和完整模型账本logs/model_calls.json。所有历史冻结文件哈希核查见validation/frozen_input_verification.json。无实验后台任务。下一步先读报告与validation/dna_repaired_ir_review.json，复核错误极性意见，修连续链关系和mitosis逐时刻微管连接；不自动扩展六节。

## 2026-11-24 V4.1
VERIFIED：V4.1阶段已执行，25项离线测试通过。极性误报限定裁决、真实IR/过程两次模型补丁、PathGeometry消楔形、连续叉推进、逐帧动粒连接与字幕修复。用户授权追加额度后DNA B4与M1均SCIENCE_APPROVED；新哈希有匹配审核，DNA剩余引物意见经802次端点观测与负对照裁决为误报，原始意见保留。当前用量见metrics.json及持久预算授权。历史V4实验目录哈希变化0，源码改动记录diagnostics/frozen_verification.json。完整报告experiments/scientific_scene_v4_1/RESULTS.md。下一步冻结approved_manifest.json与视频哈希，设计小规模公平对照和教师复核；本轮不启动Wan/Seedance，不重跑六节。

## 2026-11-25 V4.3真实实验续跑检查点
VERIFIED：worktree /autodl-tmp/code2biovideo/biovideo-v4.3。新8秒有丝分裂完整MP4、真实轨迹与关键帧已生成，sample_video.mp4 SHA256 c035449dc554645baf35a11b7855b8d0a85253ea2d06af39bf780bdde32e9f2d。模型独立审核PASS；运行1完整PASS/3部分验证；两类真实轨迹注错检出。Qwen完整视频科学PASS/视觉REVISE称重影，9张实际PNG审核双PASS；保留分歧，不联合批准。DNA/囊泡模型REVISE，整体REVIEW_INCOMPLETE。47测试通过，历史冻结文件变化0。真实DeepSeek30/Qwen4，输入216988输出93467词元，两次截断失败保留。用户最新取消建议次数上限，但不使用Wan/Seedance、不重置账本。细节以experiments/biology_expert_v4_3/{README.md,evaluation.json,manifest.json}为准。
下一步：先处理typed_planner程序集父角色绑定代理问题与前置条件实际门禁，补几何观测；DNA来源存在RNaseH/FEN1表述歧义、未见囊泡主题缺马达证据。禁止把样本帧PASS或一条窄约束PASS当作全实验成功。当前无必要付费后台任务。

## 2026-11-25 V4.3.1 / VP0已执行
VERIFIED：独立worktree /autodl-tmp/code2biovideo/biovideo-v4.3.1，基线aaee5ca。用户明确选择Wan3并授权真实试调用，Seedance0。Wan首尾图经DeepSeek计划和开发者锚点准备、独立Qwen科学/视觉PASS；真实POST一次返回403 AccessDenied.Unpurchased，request_id223c94c4-9970-9519-ac3a-3d9e87c963f8，无task_id、无Wan视频，禁止自动重提交。现有密钥有效但模型权限未就绪；需账户控制台核对开通/业务空间/北京地域。
通用可靠性审核/因果有限状态路径/定向检索/返工门禁接入现有Agent。DNA新候选精确引用修复后独立REVISE；囊泡候选精确引用失败且后续检索无进展；没有新增科学批准模型。新适配器真实重渲染124样本，关系观测248运行/107仅声明，像素仍未测量。67回归测试通过，最后20新增测试再过；冻结历史变化0。DeepSeek16、Qwen4，输入128194输出37161词元。Wan1次请求被拒，费用账单未知，Seedance仅dryrun stub。完整证据experiments/biology_expert_v4_3_1/README.md、evaluation.json、provider_runs.json。当前无必要后台任务。
下一步：先读取providers/wan/task.json，确认权限错误后在百炼模型页开通/核对空间地域，不能重复提交既有run。DNA需专门独立来源解决核酸酶与替换执行者、nick/gap；囊泡需真正含机制正文的证据。通用有限状态检查不推断自由文本别名，历史初态未声明为REVIEW_INCOMPLETE而非自动科学FAIL。保留所有历史模型、视频、审核和失败响应。

VERIFIED补充：用户提供业务空间域名后，已审核首尾图和用户原样纯文本示例各POST1次，均403 AccessDenied.Unpurchased，无task_id。累计3POST无生成。最后request_id39ad03bb-e778-991f-84d7-318140513158。后续先控制台核对空间/密钥权限，不能再说只试过旧域名。

VERIFIED权限恢复：Wan workspace retry任务2783b818-02d0-442c-ad9e-785fdcfe411c真实SUCCEEDED，5秒480P30fps，完整解码通过。用户后续希望360P先试；480P已提交且为官方最低档，现导出640x360预览，无额外高清生成。独立Wan视频审核正在进行，见v431_wan_review.log；科学批准未定。视频SHA4d433eb2815683d510802b4823fd94644b069944b4a6d97943564a24e1224009。

## 2026-11-26 V4.3.2续跑检查点
源码与产物 /autodl-tmp/code2biovideo/biovideo-v4.3.2/Code2Video。实验目录experiments/biology_expert_v4_3_2。当前没有后台运行任务。真实DeepSeek23请求（科学21+视觉2），2失败：一次9000输出截断，最后402余额不足；已知输入191720输出63478，402用量未知。Qwen/Wan/Seedance本轮0。93/93测试通过。正式科学文件hash固定见formal_science_code_freeze.json；早期开发轮通用依赖scope/action_category缺陷修后重冻结，开发失败不可当独立评测。

Immediate continuation：先读取logs/model_calls.json最后v42_21_ef4bacb6(402)和science_formal/vesicle_transport/automatic/repairs/attempt_1/{candidate.json,review.json,causal.json,result.json}。确认用户账户恢复后，保留账本并明确ack已知失败，再从既有patch/cache恢复，不能重跑成功模型步骤。当前run_reliability_formal.py没有topic级result跳过逻辑，需通过现存审计/repair缓存只恢复缺失步骤，避免多扣费。最高36为本次已有授权下界定的总调用ceiling，不重置已21。

还需完成DNA/有丝分裂正式迁移和独立复核、囊泡剩余一次有实质差异补丁；真正未见科学主题冻结后成功闭环尚无证据。若达尝试上限保留NEEDS_HUMAN_REVIEW，不为特定生物答案改通用引擎。Science总目标active，当前交付是检查点，不是完成。新无首尾帧视频没有新增付费授权，0提交。仓库旧DNA专用动画repair仍存在，topic_coupling_audit.json已披露；本轮新路径未用。

2026-11-26 14:19北京时间免费GET/user/balance复核：is_available=false，总余额-0.04CNY。无新增付费请求。check_resume.py已实现并运行，确认科学源码freeze变化0、囊泡前两次结果缓存完好、DNA/mitosis未开始。恢复状态resume_status.json；仍需用户账户余额恢复，目标active。

## 账户恢复后的最终有界实验结果
2026-11-26账户余额恢复至19.95元后，复用缓存继续，未重复成功请求。囊泡、DNA、有丝分裂各三次正式候选尝试均已完成，没有新科学模型被批准。囊泡和DNA末次候选均状态可达性PASS但科学REVISE；有丝分裂迁移末次结果见science_results.json。全部失败候选和回滚保留。Science正式冻结代码无变化。

本轮问题的答案是：尚不能证明系统能自主可靠修复新的机制模型，因此结论SCIENCE_PARTIALLY_VALIDATED，不能进入稳定维护。该结论来自实际有界实验，不继续为特定问题改引擎或无限追求PASS。剩余问题分别归因于检索证据质量/相关性、模型补丁与科学语义能力、以及已有接口的范围修订表达限制。没有证据表明需要再次扩建一套Agent。后续优先改善研究资料和模型遵循能力，并用独立新任务评测；不把这些失败主题反复调参结果当未见泛化。

先前README中的402中断是历史检查点，现已恢复并执行完毕；当前无账户阻塞或后台任务。本轮视频仍只dry-run，未新增付费视频。

最终累计用量：{"deepseek_calls": 41, "qwen_calls": 0, "wan_tasks": 0, "seedance_tasks": 0, "input_tokens": 389013, "output_tokens": 105189, "actual_cost": null, "failed_requests": 2}

实验最终证据science_results.json；已完成有界实验，结论部分验证，不是成功证明。不要继续同一主题增加补丁或重置三次尝试。

2026-11-26实验后审计发现并修复两个通用实现缺陷：schema1.1缺失state-ref字段误PASS；维持已有初态identity effect误报。新增4测试。原formal freeze结果保留，post_audit_revalidation.json对三候选重验证结果未变。没有新增模型调用或主题补丁。当前代码不同于formal freeze，需新独立评测才能支持稳定发布。

## 完成性审计补充
经最小通用反例复现，当前局部补丁接口不允许更正scope，即使独立Reviewer指出旧范围与新增事实矛盾。此为已证明的通用表达限制，不应把所有失败都归因科学来源不足。新增repair_expression_audit.json和completion_audit.json逐Gate保留部分完成与未证明项。未重跑三主题、未新增付费调用、未扩大架构。本轮3次问题返工限制已耗尽；稳定维护成功结论仍不成立。未来若修scope接口，必须新版本及独立评测，不能回改本轮正式结果。

2026-11-26通用scope接口维护在独立worktree /autodl-tmp/code2biovideo/biovideo-science-maintenance，maintenance/science-repair-scope分支。允许明确scope任务纠正范围，禁止删包含过程/新增排除/换物种与主题，精确正文证据必需。无新付费调用，不重跑已耗尽3次的主题。不宣布稳定，仍需冻结后独立机制评测。

2026-11-26独立新任务评测science_unseen_mechanism：骨骼肌收缩舒张，新任务未预给机制答案。a4ffcbb科学代码hash不变。3次DeepSeek，初模型Undefined input/output role；Schema修复9000输出截断，独立审核/科学返工未执行。初候选与失败保留，无手改，无新增生产分支。未证明稳定候选，104工程测试不能代替端到端成功。

## 协助恢复阶段（不得冒充原完全自主评测）
截断响应中candidate对象实际完整，开发者使用JSONDecoder原样提取，未编辑科学字段。该候选Schema/精确引用PASS，但独立科学和状态检查REVISE。冻结引擎随后按审核意见定向研究并进行了3次局部补丁，分别因目标超出任务、字段越权、observable参与者类型不一致而回滚。没有独立批准新模型。原自主评测失败保留；这次格式协助不能算零人工介入。没有新增主题分支，也不重置3次限制继续追PASS。

证据science_unseen_mechanism/recovered_final_result.json，10次累计DeepSeek，原始截断1次。没有后台任务，尚未证明目标。

## 补丁失败的离线归因
patch_failure_diagnostics.json列出首个错误后的全部可检测接口问题：attempt0修改ENT_SR与PROC_EXCITATION超出任务；attempt1向3个关系写scientific_name（不在允许字段），并有observable角色关系端点不一致；attempt2仍有同一实体绑定不一致。未持久化绕过门禁的候选，未批准。新机制补丁失败不应全部解释为来源缺失：生成器接口遵循/一致性是直接阻塞。该诊断0新模型请求，0生产改动。

## 发布判定与执行停止
release_decision.json核对三主题各3次和新主题有界失败，0批准新模型。Science状态SCIENCE_PARTIALLY_VALIDATED，不建议稳定维护。当前无运行任务，科学源码freeze未变。目标尚未达到；依据任务书有限尝试与禁止无限扩框架要求，现有协议已耗尽，不再自动新增主题/重置次数。继续证明目标需要另定一轮模型/结构化输出策略与独立评测协议，不能把失败包装成完成。

V4.3.3: 122 tests pass, paired editing 8/10 vs 6/10, both reject 2/2. No new approved models; R3 pupil response stopped at stage 1. New 24s mitosis candidate reviewed twice, final REVISE. See experiments/biology_expert_v4_3_3/README.md.

V5 freeze 719b38a; 1/5 videos, 0 approved, two baseline MP4. See experiments/biovideo_v5/README.md.

## V5.1 开发阶段核查
统一入口使用原始 Code2Video 分镜和代码生成。红细胞与植物细胞共交付两段 720p 候选片，均 REVISE，故未揭示或执行 Phase B。植物片在开发者辅助恢复任务后由模型修复渲染错误，红细胞科学返工渲染失败并回滚。网页实际提交停在事实审核。125 tests passed。实验及其限制见 experiments/biovideo_v5_1/README.md。

## 2026-11-29 V6 第一阶段交接

- 已核实。北京时间 18:27，在 motion-data 的 Linux、Manim 沙箱和 FFmpeg 环境运行。V5.1 基线为 `25dbd9d5379cfc7297bd8e3f46c0c596c4b8cbaa`。本地 V6 分支 `experiment/v6-phase1`，服务端隔离目录 `/autodl-tmp/code2biovideo/biovideo-v6-phase1/Code2Video`。
- 回归基线 125 项通过。加入 10 项 V6 测试后共 135 项通过。最终局部修改后再次执行 10 项 V6 测试，全部通过。使用显式测试目录和 `--import-mode=importlib`，全量命令见交付包的测试记录。旧 V3 脚本在导入时会写入历史测试目录。本次排查中触发的四处内容变更已用历史快照恢复并逐字节核对，额外生成的测试夹具已移入本轮诊断目录。后续不要对所有历史实验目录做通配收集。
- D01 真实任务目录 `outputs/v6_phase1/D01/`。OpenStax 教材支持的四条事实已冻结。三段各六秒，真实生成两段 Wan 图生视频和一段 Manim 图表。拼接候选 18 秒、1280×720、30 帧每秒，完整解码。SHA-256 为 `e7d6cb1ff7d6e913ecc2b352c0c390f09b7afade8e06f017f73dcdbb5ede7c36`。三个分镜已接受的工作版本都通过 L0，排版无重叠、无越界。
- D01 发布结论为 REVISE。红细胞形态段通过 L1，Manim 段仅显示描边高亮且返工源码两次被静态检查拦下。毛细血管段结尾形态有误，已保留降级对照。该段两次千问额度用尽，降级仅保留为对照，未提交为工作版本。保留真实调用和所有历史版本。
- 累计请求。DeepSeek 16 次、38,398 词元，Wan 文生图 2 次、图生视频 2 次，千问 5 次、11,859 词元。没有后台任务。工作候选可播放，尚未获发布批准。
- 本地交付目录为 `E:/博士/实习/agent开发/Code2BioVideo交付/V6/`，原片独立于轻量报告包。后续先读 `3_evaluation_and_cost.json` 中各分镜的观测，再决定下一轮验证。该次 D01 的毛细血管分镜审核预算已经用尽。

## 2026-11-29 V6.0.1 D01 精准修补

- 分支 `experiment/v6.0.1-d01-fix` 在服务器隔离仓库 `/autodl-tmp/code2biovideo/biovideo-v6.0.1/Code2Video`。V6 基线 `e64393ff6798056ee3378c62100daa3415e6479a`，实测提交 `2517a234ab71b045b1fc254783e1207d1cebabf6`。用户要求源码、原始响应和中间文件留在服务器。
- 143 项离线测试通过。两轮真实调用之前均先通过完整回归。任务证据和账本在 `outputs/v6_0_1/D01`，最小交付包在同级 `v6_0_1_handoff`。
- 本轮 D01 两段通过，结论 REVISE。事实表和第一段带原审核哈希复用，无本轮费用。第二段粒子穿过两侧膜线，真实 Manim 渲染后通过 L0、L1。第三段两张新首帧均因连续管腔不成立被拦截，两次首帧审核额度已用尽，未提交 Wan 图生视频。没有最终拼接视频或通过审核的第三段首帧。
- 已核实调用。DeepSeek 15 次、42,538 词元。Wan 文生图 2 次，图生视频 0 次。千问 3 次、7,797 词元。无运行中的任务。
- 后续若继续，先看 `outputs/v6_0_1/D01/scenes/scene_03/initial/t2i_1/keyframe_review.json` 与 `repair_1/t2i_1/keyframe_review.json`。本轮不得重置审核账本或复用未通过的第三段首帧。第二段的通过记录在 `scenes/scene_02/code_revalidation/evaluation.json`。

## 2026-11-29 D01 完整候选片（未完成）

- 用户优先要求完整可播放的候选片，发布状态为未完成。新增独立目录 `outputs/v6_0_1/D01_complete_draft`。前两段复用通过审核的版本，第三段复用历史未通过的真实 Wan 动画并替换未经验证的描述字幕，画面标注管腔连续性和末尾形态待修。
- 完整候选片 18 秒、1280×720、30 帧每秒，FFmpeg 完整解码、三段排版检查通过。SHA-256 为 `6032f4648bbf8a46c4a703f64bca1df5c96ff7d22075561d181897f7d0502cb4`。本次无新增模型调用。原发布审核记录继续保留。

## 2026-11-29 V6.0.2 D01 正式验收

- 分支 `experiment/v6.0.2-d01-polish`，实测提交 `6928862985842465ea1f6c6f1cf053fe059ff1c0`。150 项离线测试全部通过后才开始真实调用。
- 事实表及第一段原审核哈希复用，第二段图表清晰度审核通过。第三段第一张新版首帧通过空间拓扑审核，首版真实 Wan 图生视频通过 L0 和 L1。最终 D01 正式通过 3/3。
- 正式视频和审核在 `outputs/v6_0_2/D01`，轻量包在同级 `v6_0_2_handoff`。视频 18 秒、1280×720、30 帧每秒，完整解码 540 帧。SHA-256 为 `1ef04ba129ade91358307ab2ea4417cc63fad3d927117b5daa11330b1a69bd20`。三段排版检测零重叠、零越界。
- 本轮 DeepSeek 6 次、10,367 词元，Wan 文生图 1 次、图生视频 1 次，千问 3 次、7,627 词元。无运行中的任务。本地只保留最终视频和交付包。

## 2026-11-29 V6.1 Phase 2 D02

- 分支 `experiment/v6.1-phase2-d02-rag`，基线为 V6.0.2，实测运行提交 `56ef0036e280b1211f314571eb9f6f6279599d3d`。最终完整回归 159 项通过。
- D02 从空目录经通用 CLI 运行，无手写分镜或 Manim 种子。实测均为代理选择的程序化图表，模型生成源代码。发现通用规划、解析及渲染问题后修复基础设施并多次原地恢复，所以不是一次无中断运行。
- 实际检索采纳 OpenStax 与 LibreTexts 两个教材正文，线上零重规划。离线用例验证 Europe PMC 草坪草摘要误命中能被拦截并切换回 OpenStax。
- D02 最终 3/4 通过，第四段两次审核都要求修改，茎叶下垂/挺立和字幕同步不足。已导出 24 秒、1280×720、30 帧每秒的未核实草稿，完整解码 720 帧，零排版重叠及越界。没有正式成片。视频 SHA-256 `170621234d69d09741e6a372bc8f895859be3d3d6d5628698b4602e89471ce20`。
- 输出 `outputs/v6_phase2/D02`，报告 `outputs/v6_phase2/v6_phase2_handoff`。DeepSeek 25 次、98,300 词元。千问 6 次、16,202 词元。Wan 文生图及图生视频均为 0。无后台任务。

## 2026-11-30 V6.1.1 通用架构加固与 D02

- VERIFIED。服务器 SSH motion-data，仓库 /autodl-tmp/code2biovideo/biovideo-v6.1.1/Code2Video。分支 experiment/v6.1.1-generalization-hardening。基线 4d18b5b00700c08753d4164fa037e1ebf865d37d，验收提交 b93a4266fc117bc2681f074986da594015c6a73d。
- 170 项离线测试全部通过，含 159 项既有回归和 11 项新增测试。真实 Manim 沙箱正反例检出文字重叠、越界、低亮度、箭头穿字。全量输出在 outputs/v6_1_1/delivery_regression.log。
- D02 从空目录用标准自然语言启动。首次预跑 8 次 DeepSeek，止于规划。正式验收在新目录启动，修正证据编号匹配后从同一任务研究阶段恢复，保留全部账本，无手工分镜代码、种子或历史视频。复审使用本轮同一 Wan 视频哈希。首次预跑和中断快照均留在服务器。
- 正式 D02 在 outputs/v6_1_1/D02_acceptance。代理自行选择 3 段程序化图表和 1 段 Wan，事实表经独立审核通过。Wan 第 4 段通过首帧空间拓扑、L0 和 L1。三段 Manim 分别因标签亮度及短时长、时长及运动、末尾缺采样被 L0 拦截，未进入 L1。最终 1/4，结论 REVISE。三段的共有配色一致，第二段膜用单线，与第一和第三段双线不一致。相比 V6.1，图表代码修复 14 → 6 次，未出片的代码错误 14 → 5 次。
- 本轮累计 DeepSeek 40/40，141434 词元；Wan 文生图 1/8、图生视频 1/5；千问 4/14，10497 词元。无运行中任务，不重置现有调用账本。
- 草稿 UNVERIFIED_DRAFT.mp4，24 秒、1280×720、30 帧每秒，720 帧完整解码通过，外层字幕排版零重叠零越界。SHA-256 5996cffb9f15d574b99f5f460d97af8cddea7d187288720116b7efe6186324f2。轻量交付包 outputs/v6_1_1/v6_1_1_handoff，下次先读其 1_SUMMARY.md、3_evaluation_and_cost.json 和 7_failure_traceback.txt。
- 下一轮优先核查 Manim 模型返回多段 JSON、零时长等待和计划状态与实际时间采样之间的接口问题。保留本轮原始代码、运行输出及结论。源码和过程文件留在服务器。

## 2026-11-30 V6.1.2 通用工程收敛与唯一一次 D02 验收

- VERIFIED。服务器 SSH motion-data，项目 /autodl-tmp/code2biovideo/biovideo-v6.1.2/Code2Video。分支 experiment/v6.1.2-general-convergence。基线 b93a4266fc117bc2681f074986da594015c6a73d，验收提交 40d4e8f5d726d740fc7541ad0dad1f252b71494e，启动及结束提交一致。
- 离线 181/181，含既有 170 项及新增 11 项。实际沙箱验证 5.7 秒补齐、6.8 秒封装成 6 秒、零等待跳过，极端短片和暗色文字仍拦截。日志 outputs/v6_1_2/regression.log，沙箱结果 outputs/v6_1_2/sandbox_smoke/smoke_results.json。
- 唯一一次 D02 验收从空目录启动，没有人工干预、断点恢复或历史素材复用。事实表独立过审冻结；首末候选的首状态与开场契约字段冲突，第二候选经独立审核发现短生成式镜头包含相反动作，以及首状态和字幕提前。三次尝试用尽，规划未冻结。REVISE，0/4 双审，分镜渲染、Wan、千问以及视频均未发生。DeepSeek 8/35 次，28,418 已知词元。应用返回了结构化 RENDER_FAILED，命令退出码 0。无后台任务。
- 本轮证据 outputs/v6_1_2/D02、acceptance_run.json 和 v6_1_2_handoff。失败规划和审核原样留存。后续先核对交付包 2_research_and_plan.json 的三版候选与独立审核。潜在修复方向为规划器只输出一个首状态真源、整理逐次修复反馈并保持独立语义审核；该方向尚未实施或评测。本轮唯一验收与账本保持冻结，不追加运行。

## 2026-11-30 V6.1.3 规划热修复

- VERIFIED。服务器 motion-data，项目 /autodl-tmp/code2biovideo/biovideo-v6.1.3-worktree/Code2Video，分支 experiment/v6.1.3-plan-hotfix，验收提交 256bb750b65776593a70e0c9e431546f2a359f20。生产变更只在 scene_plan.py，附三项新测试及一项旧规划断言更新。184 项离线全过。
- D02 从空目录启动一次，零历史复用，启动结束提交一致。事实表冻结，规划独立审核一次退回、一次通过。四段均为 Manim；本轮没有 Wan 实测。第一段运动幅度不足，第二段膨胀机制未获 L1，第三段水粒子真实跨界未获 L1，另有语义返工的预渲染超时且流程自动回滚；第四段双审通过。
- REVISE，1/4。24 秒草稿完整解码 720 帧，SHA-256 3975f0d4bc1b21ad54ab7ee904535eab44f9933cbc1e5943297d0f7d4302e2d0。DeepSeek 16/35、77517 词元。千问 4/12、13204 词元。Wan 两项零。无运行中的任务。
- 完整结果 outputs/v6_1_3/D02，轻量包 outputs/v6_1_3/v6_1_3_handoff。若继续，先读 2_research_and_plan.json 与 3_evaluation_and_cost.json，保留冻结结果和原始审核。

## 2026-12-07 教师成片复核开发分支

以 v6.6（f8c3b99）为基线，development/teacher-review 增加独立复核命令 review_lesson.py，LangGraph 和 SQLite 保存教师等待点与决定。4 项跨进程回归通过。另以 V6.6.1 两个已通过自动验收的整片和 V6.6.2 草稿副本回放，两个候选恢复并记录模拟退修，草稿被拦截。此次验证覆盖审核入口；学科评审与生成质量评测留待真实标注。技术选型与验证计划见仓库根目录。

## 2026-12-07 多源检索开发分支

development/multisource-rag 在教师复核版本上加入可复核的外部证据、混合召回与重排、分镜相位选图和段落追踪。Linux 定向回归 26 项通过。固定八段原文、十二道英文开发题的名次见 experiments/evidence_retrieval/results.json。新增六对切点历史对照。尚待独立主题、教师盲标与整片同预算验证。

## 2026-12-07 实时取证与分镜多图

服务器 motion-data 运行目录 /root/autodl-tmp/code2biovideo/tmp/live-evidence-1207a。中文帝王蝶需求自动生成四个查询，通过两页来源冻结五条事实。动态选图使用九个候选，最新回放覆盖幼虫、蛹、成虫，缺卵。指定来源五项选择命中图注。详见 experiments/phase_references。分镜取证三项后续对照设计见仓库 docs。

## 2026-12-07 按分镜缺口补图

服务器 runs/monarch-gap-v2 从两份已审核来源补回帝王蝶卵图，原三图的哈希一致，重复读取命中缓存。34 项定向测试通过。另用预先指定学名的金凤蝶幼虫空候选夹具完成一次联网补图。复核文件为 experiments/phase_references/gap_replay.json 和 gap_swallowtail.json，其他模块的实施顺序见 docs/分镜取证与生成审核的接入计划.md。

## 2026-12-07 分镜问题与按图型选图

服务器开发分支 development/live-evidence。四种新物种阶段联网例通过，帝王蝶回放保留原三张并补回卵图。固定池八题比较和二十条真实分镜问题结果见 experiments/phase_references/README.md。服务器实验目录 /root/autodl-tmp/code2biovideo/tmp/scene-evidence-1207b。board-final 留存选图追踪，plan-b 留存分镜与原始模型回复，monarch-release 和 live-release 留存复测。后续需增加可读时序图来源并验证图面内容。

## 2026-12-07 过程证据起步

服务器 ordered-evidence-1207c 保存十项原文审计与跨主题来源探测。恢复国家公园管理局正文链接中的化蛹视频线索，尚未取得核验帧。含羞草和种子萌发检索出现主题相关但缺少前后状态的图。后续以同池顺序反转、单张终态和不同个体为对照。审计脚本与段落媒体回放路径见 experiments/phase_references/README.md。

## 2026-12-07 过程事件的定位实验

服务器 ordered-evidence-1207d 留存两部原视频、seed-audit2、leaf-audit2 的帧与判定和 challenges 的同池负例。水稻、含羞草都找到有序画面，帝王蝶仍缺化蛹的可核验时间点。视觉审核误收跨个体拼接一次。复核与复跑见 experiments/phase_references/event_acceptance.md。服务器此开发检出使用 GitHub 账号 chu62928-cloud 的作者和提交者身份。

## 2026-12-07 服务器工作区整理

服务器固定 Git 工作区为 /root/autodl-tmp/code2biovideo/BioVideo，直接关联 GitHub 的 development/live-evidence。暂定发布标签 v6.6。最近实验在同级 runs，V6.5 与 V6.6 原始验收输出在 runs/release-acceptance。旧版本映射在 archive/inventory/versions.tsv，本地改动和历史现场在校验过的 archive/checkouts-20261207.tar.zst。V5.1 网页在 services/web-v5.1 运行。新位置的命令行入口可用，91 项相关回归通过，核对了两部原片及六张定位帧的哈希。

## 2026-12-07 事件身份连续性修复

服务器 runs/specimen-continuity-1207 下 frozen-final 与 live-final 分别保存冻结及重新生成回复的回放，均拒绝三种负例。水稻换样断点为第 4→5 帧。独立事件定位脚本增加局部特征跟踪、补帧和重复帧检查，误拒记录见 experiments/phase_references/event_acceptance.md。

## 2026-12-07 视频事件核验与镜头参考

服务器 runs/event-integration-1207 留存原样回放、补做的含羞草细检、两部真实素材的请求级验证和测试日志。水稻、含羞草均通过粗细定位，水稻三个负例全部拒绝。V6 支持冻结事实后人工绑定已核验的事件，分镜取得事件文字和原片时间，镜头审核取得按序排列的参考帧。94 项回归通过。成片效果待对照评测，使用步骤见 experiments/phase_references/event_acceptance.md。

## 生物科普视频的自然动作评测

服务器 runs/teaching-motion-1207 留存水稻与含羞草的文生图失败、实拍首帧复核、四次五秒万相生成及四维评审。参考组在含羞草上改善图文对应，水稻上引入错误结构，四个镜头的动作表现均待全速盲评。相关回归 94 项通过。实验入口和结果见 experiments/teaching_motion/README.md。

## 仓库目录迁移

当前应用直接从仓库根目录运行。目录职责及完整目录树见 docs/仓库结构.md。旧源码快照通过 Git 历史查阅，历史验收报告和交付按版本保存在 results。服务器的运行数据在同级 runs。生成入口的 manim 和 auto 混合配置均通过参数验证。万相动作实验从 cases.json 读取教学样例，新知识点可通过 --cases 指定。

## 陌生题端到端试验与技术优先级

服务器 runs/pupil-classroom-1207 保留“瞳孔如何响应光照”中文18秒混合任务。baseline 从正常入口取证，revision 与 revision-ids 复用同一冻结事实，三次均在分镜阶段退出，未生成成片。基线与首次修订分别遇到几何表达能力冲突和中文显示名混入机器 ID；补充通用 ID 诊断后，仍有条件与响应时序冲突及无法测量的轮廓约束。31 项相关测试通过。盲评包 blind 含上一轮四段匿名原速视频的无教学字幕和有教学字幕版本，独立人评待收集。不得用这些材料宣称整片对照完成。

下一优先项是分镜约束下的局部修订：根据结构化错误只改冲突镜头，保留已审核事实、共同术语与预算，并在同题基线上比较渲染成功率、重试次数与耗时。技术候选按可检验收益推进：先固定失败轨迹回放，再试 JSON Schema 约束输出；跨阶段耗时归因需要时接入 OpenTelemetry；仅在段落召回成为瓶颈时对照 BM25、语义检索与 RRF。持续保留 Manim 与万相双路线，封存题与调试题分开。

## 分镜字段级局部修订

开发分支在独立审核时收集镜头编号、字段和问题序号。覆盖全部阻断意见时向模型请求字段替换，校验编辑范围后重新执行全分镜结构与语义审核。可见实体通过状态中的标识参与样式匹配，支持中文叙述。服务器 runs/pupil-local-repair-1207g 复用冻结事实及部分先前模型响应，实际修订 scene_03 的六个合同字段并通过结构检查。第二次语义审核仍发现扩张肌驱动与瞳孔复张时序不符，任务在原规划预算内退出，无成片。33 项定向测试通过。下一步用原候选与教师可核对的逐事件因果次序检查修订收益。

## 分镜因果时序检查

服务器 runs/pupil-causal-order-1207 保存了冻结候选、局部修订、回归和正常入口记录。分镜可声明引用教学事实的可见因果事件，程序逐一解析状态及时间，检查需要分开讲解的动作是否先展示原因。对第 3 镜的受控模型修订，括约肌收缩和扩张肌活动分别位于镜头进度 10% 和 60%，对应瞳孔变化改到 18% 和 68%。三个声明的时序冲突归零，前两镜与字幕一致。原结构化数据中这几组事件同刻；审核意见中对画面先后的描述尚无实帧可验证。光照条件在该镜不可见，这次验证集中在驱动和结果。38 项定向测试通过。独立正常入口尝试在第 2 镜的跨镜主体继承检查退出，未渲染。后续优先明确生成镜头共享的主体标识，并对整片验证实际绘制的事件与时间轴是否一致。

## 瞳孔教学样片与正常入口验证

服务器 runs/pupil-delivery-1207 保存常规预算、扩大预算、同拍拆分和入门级范围四次正常入口记录。分镜现可声明跨镜主体标识；只对已声明因果方向的同拍事件试行错开，保留可审核的变更。40 项定向回归通过。冻结事实的完整任务仍未通过分镜独立审核；入门范围另行检索并冻结较少事实，也出现同时对比与连续叙述冲突。正式入口未生成获批成片。项目目标是通用、可独立审核的英文生物科普教学视频。

pilot/pupil-reviewed.mp4 为人工编排对照，时长 17.5 秒，万相生成首帧，Manim 机制示意，中文字幕。原图生视频里瞳孔变化方向与提示相反，故交付样片改用静态外观引入。测得成片瞳孔宽度为 132、74、158 像素（5.5、9.9、16.5 秒），对应先缩后扩。来源补核：美国国家眼科研究所 How the Eyes Work。估计流明通量或生物学反应速度均不属于此测量。各版本和错误报告保留在服务器；样片没有进入正常入口的自动验收统计。

### 2026-12-07 无字幕时序审核实测

服务器实验保存在 ../runs/blind-pupil-motion-1207/，含抽帧脚本、两轮提问、模型原答和调用记录。qwen4-max 对每段的五帧先描述孔径方向，再对照“强光后缩小”。Manim 正序识别缩小并通过，倒序识别扩大并退回。万相正序和倒序均识别为稳定并退回。按抽帧图穿过瞳孔中心的水平线复核，万相正序孔径与虹膜宽度之比从 28/83 增至 36/84。此次原片判定正确，但模型漏检了扩大，倒序误拒。后续审核应分别评价方向识别和教学要求判定，对细微变化验证目标局部放大与相对尺度测量。此次为离线评测。

### 2026-12-07 相对宽度检查接入镜头返工

分镜可声明测量窗口、主体、稳定参照和宽度变化方向。生产镜头审核在原片上定位端点、沿像素边缘复核宽度，并对定位失败尝试一次局部裁剪。方向相反会进入已有动作返工路线，判定依据不足则保留待核。服务器 runs/relative-width-1207 下四个同题正反序对照均得到预期方向。loop 从既有原片和首帧启动单镜 run_scene，原片因扩大被退回，实际调用万相重新生成。新片首次定位失败，针对同一新片补做自动裁剪复审后，相对宽度从 64/182 变到 30/96，差异仍落在当前像素容差内，未批准交付。该验证使用预置分镜，只审核两端净宽度，未验证跨题表现。35 项定向回归通过。下轮先用固定镜位、整体缩放和中途逆转的独立样例评测中间帧与端点判断。

### 2026-12-07 固定构图和单向动作审核

分镜可按教学目标声明 fixed_framing 和 monotonic，在指定时段均匀采五帧。固定构图要求直接进入万相动作提示；在两像素测量容差之外，参照宽度允许 10% 变化。runs/framing-audit-1207 下三个程序生成的质壁分离示意对照分别识别为通过、整体缩放和中途逆转。loop 使用预置单镜，按上一轮失败原片检测构图漂移后自动返工。新片五次测得虹膜宽度均为 182 像素，瞳孔宽度依次为 64、64、48、28、56；第 3.63 至 4.83 秒反向，候选被退回。38 项定向回归通过。五帧检查仍有采样空隙，自动切换表现方式及整课交付待验。

### 机制镜头在万相连续失败后试用 Manim

自动模式会核对两份不同原片的相对宽度失败证据，结合教学请求、事实和连续性约束判断能否切换。通过独立分镜复核后渲染，宽度、程序检查及独立视觉审核全部通过才提交替换。试验复用两个历史失败片段、单条冻结事实和预置英文分镜。runs/mechanism-switch-1207b/rendered 保存真实 Manim 尝试，首次宽度方向通过但虹膜几乎不可辨，后续修订分别遇到边界难定位、画面布局与动作检查失败，均未交付。21 项定向测试通过。后续优先绑定主体与参照的独立几何及其首帧形态，验证实际画面辨识度。沙箱渲染使用可遍历的独立运行路径，结束后归档到 runs。

### 固定流程与自主审核员对照

runs/control-review-1207 下保存同一瞳孔镜头两组连续修订、同一模型 qwen4-max 的四条独立轨迹。固定流程给出预定实帧和已有宽度测量，自主组从同一初始概览自行选择补帧、读测量或结束。尺寸修订组均退回，标签修订组固定流程退回，自主组未追加证据直接通过，同时报告形态问题持续存在。四次调用账本分别记录固定组 1+1 次、自主组 2+1 次。当前属探索性回放，无教师盲标。生产视觉审核新增多问题列表、阻断项一致性判断及前轮问题传递；前置程序检查仍可提前结束。25 个定向测试通过，8 个未选。

### 按科学约束与视觉证据联合审核

docs/视频审核设计依据.md 记录 VBench、VideoAgent 和 Anthropic 的适用方法及验证计划。普通可审核候选的程序检查或相对宽度阻断后继续收集视觉问题，合并返工意见；缺少旧版图像时撤销“持续/新引入”归因，保存模型原判断。runs/combined-review-1207/final 重新通过镜头 evaluate 回放两次既有万相失败，分别检测到构图漂移和反向运动，两次均得到视觉 REVISE 和两条发现。28 项定向回归通过。跨题教师评测、稳定问题编号和自主补证在正式入口的效果仍待验证。

### 新需求正常入口交付盘点

runs/delivery-baseline-1207 留存两次全新输出目录下的 18 秒英文单机制正常入口尝试（auto，不强制混合）。首次冻结四条事实，四轮分镜修订后仅剩绘图描述 105 字符超过 100，未渲染。第二次冻结失败，记录的缺失项包括 brighter、anatomy、illumination。事实起草改为仅纳入教学所需条目，校验同步允许 1–5 条；分镜对超长描述单字段缩写后仍执行完整审核。第二次运行时进程尚加载旧版三条下限，最终组合尚未全链路验证。独立核对旧版 D02/D03 的批准记录和视频均存在。下一优先项是对照逐字引文区分真实缺证与覆盖误判，并用同一入口完成科学与画面双审。

### 分镜描述长度复盘

服务器 runs/geometry-limit-check 用上轮保存的 105 字符原分镜复现唯一结构错误。删除 geometry 的 100 字符上限与自动缩写调用后，同一候选的 3 个镜头通过完整结构校验，原文无损。16 项定向测试通过。用冻结事实与 PLAN_AUDIT 独立回放时，模型退回并要求连续示意镜头填写仅供生成式镜头使用的 continuity_from_scene_id，需核实画面/状态连续性而非采信字段建议。这是审核回放，尚无新的获批成片。核对上游 showlab/Code2Video 基线 6375092，README 明确 Planner/Coder/Critic，src/agent.py 由 TeachingVideoAgent 的 Python 方法组织生成、渲染、反馈与有界重试。

### 新目标气孔与静脉瓣试验

服务器 runs/active-goal-lessons.txt 指向本轮活动目录。两题均从英文需求独立启动。静脉瓣第三轮文献检索的候选多为心脏疾病，两个全文请求超时，未核实瓣叶开合机制。气孔首轮因结构重试耗尽规划预算，进入第一次科学审核后无修订机会；修复后自动恢复，分镜获批并进入四镜渲染与实帧审核。截至记录时仍在运行。12 项分镜回归通过。

### 两题原始运行结果

气孔恢复运行产出 UNVERIFIED_DRAFT.mp4，四镜均未通过，程序将成对结构简化成嵌套椭圆。渲染选型现在识别可见实体的左右配对和设计中明确的 pair；原分镜回放四镜均选自由绘图，尚待验片。欧洲文献库实际对照中，通用词前三篇均偏离静脉瓣，限定标题摘要的对象短语后出现相关研究。检索规划加入通用对象短语要求。静脉瓣独立第二次运行冻结事实后因跨镜状态不一致停在分镜；该运行不能归因为文献改动的效果。13 项相关测试通过。

### 2026-12-07 分镜审核与因果返工

气孔第二次独立运行的原始审核 v6_028.response.json 中同时有 REVISE 和 PASS。原解析失败返回空对象，导致错误归因为分镜。审核适配器现在遇到多份结论会在原分镜上独立重审一次，连续无有效结论会报告审核失败。冲突结论的两项回归覆盖通过和失败路径。静脉瓣恢复运行发现血柱已处于 moved_up，镜头没有新事件却将其用作因果结果。局部返工现提供带角色、实体及可见时刻的诊断。两题仍未获批。气孔最新恢复停在两侧保卫细胞的跨镜状态冲突。24 项针对性测试通过。独立新题 diffusion-holdout 已从正式入口冻结事实；运行目录见服务器 runs/active-goal-lessons.txt，检查其 result.json 与 trajectory.jsonl。

扩散新题在首轮冻结事实后，审核把万相的输入帧指针当成 Manim 跨镜主体继承的必要条件，气孔题也有同一冲突。修正审核说明，并在规范化时记录和清除程序动画上无效的输入帧指针。真实扩散任务恢复后分镜获批，进入逐镜渲染。13 项渲染路线及继承回归通过。

扩散运行最终生成 18.000 秒的 diffusion-holdout/UNVERIFIED_DRAFT.mp4，三个镜头均未获批。第二镜通过程序检查，视觉审核指出本应扩散的色素被画成持久实心椭圆。第一镜修订仍以色团包络变化替代独立粒子运动。三道新题获批数为 0。下一步按镜头要求核对生成器支持的运动类型，比较同一批镜头的粒子轨迹、浓度分布与独立视觉判定，再用新的未见任务验收。

### 动态平衡检索与粒子轨迹回放

对已冻结扩散分镜进行两次独立回放，三镜均通过选型检查，两个回放各获批 0/3。第二次三个镜头均实际渲染。首镜通过视觉审核但程序未检出足够运动；第二镜程序识别到 40 个运动对象，视觉审核发现粒子形成向外扩张的壳层，中心浓度梯度不符；第三镜指示线布局失败。20 项相关测试通过。动态平衡原始新题中，首次审核的 16 段材料缺少原教材中已有的“分子仍在运动但无净移动”句子。按审核指出的机制分别检索并交错排序后，原数据回放中该句排第七。现在新的引文集合可进入审核，同一来源可重复使用。正式新运行位于活动目录 equilibrium-rerank，需要检查其轨迹和结果。四个不同目标尚无获批成片。

动态平衡题从单句目标独立复测。第一批证据退回，按缺失机制重排后第二批的两条事实经独立审核获批，任务进入分镜。12 项研究与分镜回归通过。第三镜重复演示上一镜已完成的平衡过程。局部试验加入前镜终态及同镜字幕、动作修改权限，13 项回归通过，两次恢复均未走出分镜；最后一次模型还返回未授权的第二镜实体，系统拒绝补丁。下一步检查局部修订的依赖范围和分镜基线，优先处理已发生的动作与持续状态的冲突。

动态平衡分镜在单实体修订连续产生相同方案时，改为允许联动修订该镜头的动作、字幕和继承状态，并传入独立审核原意见。正式入口恢复后分镜通过，第三镜承接第二镜的均衡终态。最终为 VIDEO_CANDIDATE，equilibrium-rerank/UNVERIFIED_DRAFT.mp4 经 ffprobe 检查为 18.000 秒，三个镜头均未获批。第一镜膜标签越界，第二镜标签与膜边框重叠，第三镜布局和运动检查失败。13 项分镜回归通过。下轮优先检验图内标注布局与局部运动的实际帧测量。

### 2026-12-08 镜头返工工具

正式 V6 的自由绘图返工入口支持模型根据实际检查结果、通过项和历史动作选择移动文字、按基线行号修改源码或重新生成。局部修改仍需代码预检、渲染与独立审核。动态平衡三镜固定输入回放 equilibrium-agent-lines：模型三次选择源码补丁，两份通过预检并完成渲染，均未通过布局审核；一份使用不可用的绘图调用。18 项工具与返工回归通过。肘部拮抗肌独立新题 joint-new 单次入口完成检索、分镜和候选合成，结果为 VIDEO_CANDIDATE。该运行使用开发过程中的早期两工具版本；三工具版本尚未完成新题端到端验证。大文件仅在服务器。累计五题无获批成片。

向光性正式入口首次运行在分镜中混用了两类测量字段。规划器、审核器与校验器现共享可测几何关系说明。恢复运行后，该项结构阻断消失，又遇到一条 231 字符的姿态描述触及 220 字符限制。移除内部姿态描述长度门槛及截断，保留非空、时序、因果和独立科学审核。23 项定向测试通过。再次恢复后，审核发现两株幼苗的开场画面与继承的弯曲状态冲突，分镜退回，未渲染。累计六个新题无获批成片；恢复运行不计入首次通过率。

### 2026-12-08 取证和分镜之间的返修

新题 seedlings-conditions 首次停在取证。已有引用支持外观对照，草稿附加的机制解释被独立审核退回。正式入口现在可以在检索次数用尽后，按原始教学目标和现有证据重写一次并重新独立审核。恢复实验揭示另一个阻断：事实审核通过后，词面覆盖检查仍要求原文出现 appearance。现由语义复核绑定事实 ID 与可验证的逐字引文。该题恢复后事实表获批，分镜仍被退回。breathing-model 首次取证获批，在分镜实体标识及因果描述处退回。向光性恢复也未通过分镜。跨学科压力题 comparison-new 停在分镜图层顺序。恢复实验单列，不计入首次成功。对照样本增加持久身份，局部返修保留归属，带显式实体 ID 的列表可以无损转换为映射，重复 ID 仍需修订。英文成片须经原有发布审核。运行目录 ../goal-lessons-kXgV。

### 分镜局部返修与恢复实验

正式规划入口支持将同一轮全部可定位的结构错误映射到镜头和字段，由模型一次提交局部替换，或说明需要重新分镜的依赖。固定片长沿用已有时长分配器重算字幕和状态的时间窗口。幼苗对照复测发现校验阶段接受的 entity_id 列表在返修阶段触发 AttributeError，现提前归一化。27 项相关回归通过。breathing-model 和 seedlings-conditions 两个恢复实验已通过分镜进入渲染。bone-joint-motion 独立从单句输入启动，事实表获批，分镜仍被退回。上述恢复均不计为新题首次获批。

### 2026-12-08 器官尺度和表示方式

宏观器官现在可以显式声明为示意图。规划、审核、校验和局部补丁共用 view_mode；万相转示意图保留生物尺度。骨关节恢复时原尺度错误消失，后续因实体可见性与因果状态退回。新题 accommodation-near 首轮取证通过，最终分镜因因果路径与调焦起止状态被退回，未渲染。尺度和规划相关 22 项通过，扩展检查 21 项通过、1 项旧运动反馈测试因输入缺少 observable_contract 失败。两项既有恢复实验 breathing-model 和 seedlings-conditions 最终均为 18 秒 VIDEO_CANDIDATE。

### 事件依赖的单处声明

正式分镜入口支持在实体事件上声明直接前因，由程序生成用于审核和渲染的因果关系。肌腱传力新题的模型输出已实际使用 caused_by，首轮取证获批，最终分镜被 59 字符条件标签挡住。已接入字幕合成器实际像素测量，较长但可容纳的条件标签可进入审核。近物调焦恢复仍因第三镜晶状体起止状态同字幕矛盾退回。树影为附加物理压力题，取证停止。三次运行均未产出获批成片。24 项因果、分镜、运动返工回归通过，含旧运动反馈及重复代码拦截测试。

分镜局部状态返修现携带原始需求和完整分镜，能同步修改关联字幕、可见动作和因果关系；同一镜头的相互冲突修改会退回。肌腱传力与近物调焦恢复运行均合成 18 秒候选片，布局与形态审核未通过。叶片蒸腾首次取证失败；恢复时事实表获批，最终分镜的可见几何关系字段混用，未渲染。静脉瓣同题重测停止在分镜。事实返修支持用多个逐条绑定证据的事实替换一个未通过的复合事实。用蒸腾的原始分拆回复从首轮检查点回放，四条已通过事实保持原样，两条新事实送达独立审核入口；该回放只验证送审。

分镜结构审核现在报告误放测量关系的适用字段，并允许同一项局部返修联动源字段、目标字段、动作及事件。一次结构校验成功后重置该周期的结构重试计数。蒸腾正式入口恢复时第八次编辑移除了不适用的终点测量，进入独立审核；因分镜将已打开的气孔再演示为正在打开而退回。新题 ear-vibration 首轮事实获批，第三镜扩展到听小骨，箭头跨镜复用引起连续性审核退回。无获批成片。26 项相关回归通过。

授粉新题 petal-pollen 从一句需求首次运行。检索规划提取需求原文中的给定条件、可见事件和终点，同一范围随事实表传入分镜与审核。该题首轮事实审核通过，终点为花粉落到柱头。运行生成 18 秒候选片，未获发布批准。审核定位到花粉运动时序与形态问题，并触发自动修订；后续审核预算受限。候选片保存在 ../goal-lessons-kXgV/petal-pollen/UNVERIFIED_DRAFT.mp4。

授粉固定画面回放对第三镜两个原始视频逐帧取色，橙色花粉与紫红柱头的三像素邻域首次相邻从 3.967 秒提前到 2.667 秒，和要求延迟到达的返修方向相反。该指标依赖这部片的固定色板。第一镜结构化方案重复相同动画，第二镜形态返修时替换的标注会被旧标注覆盖。已允许保留模型提出的新标注并重新执行布局检查，重复动画可转交现有 Manim 源码返修入口，接触/分离的轮廓测量要求继续约束渲染。18 项相关测试通过，修改后新题成片效果待验证。

授粉返修的工作候选实际保留的是 preflight_repair。分镜和成片审核现支持 first_arrival，读取扁平示意图逐帧着色区域，检查对象是否在指定时间窗首次靠近目标。对旧分镜手工声明 3–5.5 秒抵达时间窗，仅用于固定输入回放，使用正式像素测量器测得原片 4.0333 秒通过，返修片 2.7000 秒过早。16 项关系和补丁测试通过。新题是否能自动选择该能力并产出合格成片待验证。

短目标分镜现在可在片长、每镜时长与混合表现要求下选择 1–5 镜；原先最低 3 镜会直接退回合法的两镜提案。单镜 6 秒及双镜 18 秒校验通过，相关回归共 15 项。新题 root-gravity 在改动前首次运行取证通过，分镜因宏观弯曲动作与渲染路线意见冲突退回。新题 blink-reflex 在改动后首次运行停于取证，未进入分镜。缩短分镜对整片通过率的效果尚未验证。

眨眼取证第三轮 Europe PMC 的实际错误为读取超时及检索耗时上限，未返回文章。检索器现在遇到全为超时的失败会在同一轮尝试下一来源，同时保留后续轮次重试原来源的机会。已在该轮真实错误记录上回放超时分类，4 项定向测试通过；补取证据及首次成片效果仍须正式运行验证。

眨眼从空目录重测仍停在事实审核，此次未触发来源超时，现有证据未支撑完整闭合及再睁开的运动顺序。新题 food-chain 首轮事实审核同时出现未解决的审核编号和明确的证据缺口，以前直接结束。现在有具体缺口时继续已有的有界检索循环。正式入口恢复运行后事实表和分镜获批，18 秒候选片完成。四镜分别被形态、运动、布局、布局审核退回。此为恢复结果；首次交付仍未获批。

### Freeform diagram repair and compound findings

Food-chain scenes 2 and 3 had both measured motion and label failures. A LAYOUT classification could ask the source generator to preserve timing even when motion failed. Source repair now receives compatible instructions to address both. When the IR model explicitly declines a scene contract, subsequent repairs to its rendered freeform baseline reuse that routing decision. A changed scene or evidence context is reconsidered. Whole-scene approval is still required for cross-scene source references. No per-topic assets or rules were added. A routing regression and related preflight, repair-interface and action tests passed (17 tests). This is routing evidence, not first-run lesson approval.

Leaf venation scene 1 replay showed identical biological geometry and empty event arrays in the initial and repaired structured diagrams. The repaired diagram only added a timed callout. When measured motion fails, the compiler now compares non-callout declarations against the failed structured baseline before rendering. Replaying the saved proposal in an isolated directory selected freeform source repair. This replay verifies routing, not video approval.

Presentation repair now authorizes changes to the same scene's design, poses, captions and opening/action/ending descriptions together. The saved plant-turgor scene 3 review had previously authorized neither design nor opening/ending. A live replay of that exact input revised nine fields and passed the original panel-count validator. Nine targeted tests passed. A separate normal resume still stopped on scene 2 with a causal link missing its visible endpoint. Neither experiment produced an approved lesson.

The plant-turgor semantic repair could edit causal links while being unable to edit the corresponding entity timeline. The common repair scope now includes that timeline for the same shot. A fixed-input live replay initially duplicated the opening pose as a timed event. With explicit instructions to resolve each endpoint to a unique timestamp, all three replayed contracts passed causal validation. Thirteen existing targeted tests passed. Video approval requires a separate end-to-end run.

正式 V6 取证入口使用四工具研究代理。每次模型选择一个工具，根据新来源、已下载正文或审核缺口决定下一步。送审前持久化规范化段落集合的哈希，跨重试去重。核心声明须有可核对的引文，示例或常识桥接须引用本轮核心声明。新旧来源清单都可用于下游选图。服务器 research-tools-final-food-chain 与 research-tools-final-blink-reflex 分别用一次和三次工具行动冻结了事实表。该结果衡量自动事实审核，尚不能代表最终视频通过率或人工科学审核。运行数据保存在服务器。

阶段 2A 进行中。flow_chain 使用无坐标拓扑、刚体剪影、按时间窗求解的文字槽位和实际解码帧的事件审核。固定食物链分镜回放 flow-2a-replay-6uod 的 replay_c 两镜均走编译器。首镜三个标签与两个传递事件通过程序检查，独立审核退回右侧文字边距。次镜独立审核退回形态和箭头时序。后续调整了轮廓审核、合成边距及箭头展开。6 项拓扑、布局和实际编码视频测试及 9 项标注回归通过。空目录 flow-2a-goal-Rm0D 冻结事实表，分镜重复生成未对齐的实体事件，最终 RESUMABLE。此前 flow-2a-goal-zuwe 已到逐镜审核。阶段 2A 验收仍须获得 TERMINAL_APPROVED。阶段 3 与 2B 待该验收后开展。

阶段 2A 固定输入 rigid-review-WtKB，scenes/scene_01/spacing 与 scene_02/spacing 均经 flow_chain 渲染并通过完整 L0。L1 两次返回阿里云 Arrearage，未取得视觉判决。恢复服务后重用已生成视频和审核拼图。阶段 3 初步接入事件终态和声明引用派生。空目录食物链与眨眼均通过取证和分镜，最终均为 RESUMABLE / VIDEO_CANDIDATE。食物链仍有镜头路由到自由绘图；其冻结声明包含热量损失，简化条款没有明文排除。调整事实起草提示后的效果待重新验证。未完成 2B 和跨题验收。

服务器 V6 视觉审核已切换到 qwen3.8-flash，关闭深度思考，模型与思考设置参与缓存标识并记入调用记录。固定回放 rigid-review-WtKB 的 spacing 候选复用原有拼图完成两次独立审核，首镜因连接线端点与主体轮廓有空隙而 REVISE，次镜 PASS。

固定分镜首镜 contour-review-tTY9 改用沿连接轴与透明蒙版可见轮廓求交的端点，L0 与 Flash L1 均通过。与 rigid-review-WtKB 的已通过次镜拼接为 fixed_storyboard_replay.mp4。此为工程修改后的固定输入复测，尚待空目录全流程及正式跨镜验收。

Harness 第一检查点。从 dd8974b 建立独立调度包和永久架构协议。服务器 tests/test_harness_loop.py 的 10 项离线测试全部通过，阶段 1、2A、分镜相关选定回归 42 项通过。制作代理按模型返回的工具和参数执行，调度器按镜头生命周期和审核状态推进。生产服务适配、正式入口与真实食物链重启验收列入第二检查点。第一检查点的模拟发布不作为成片成绩。

Harness 第二检查点。基线 68e8b1c。服务器 goal-lessons-kXgV/harness-restart-3bZV 从旧首镜 REVISE 和次镜 PASS 导入相同视频与事实哈希。制作代理选用新版编译器，首镜提交 L0 后进程被 SIGKILL，正式 --resume 直接审核落盘视频，次镜无新增按镜头计费调用。装配初版跨镜被拒，加入导演生成的英文提示并再次审核后，18 秒 1280×720、30 FPS 成片 VIDEO_APPROVED。final_video.mp4 SHA-256 为 34943c6330d12e4bca06c9b8668db7c509e754e2ab177b8de1cfad716f81f174。调用与状态记录位于该目录 calls/model_calls.json 与 harness_state.sqlite。中断时一个制作代理调用保留 pending，无法据本地账本核定供应商结算。开发中多次恢复并更新装配审核实现，此为真实检查点验收。10 项离线 Harness 测试通过，全量回归一次 367 通过、3 失败，三个失败均在原提交独立复现。后续为阶段 2B 的开合和梯度插件及跨题验收。

Phase 2B offline checkpoint, implementation 3b10f10 (baseline fb5290f). All 431 tests passed in 740.69 s with one audioop dependency deprecation warning. The 24 new tests cover seven decoded positive modes, nine corrupted clips, six invalid contracts, three-plugin mock dispatch and subtitle sizing. Both protected Harness files have zero diff. The real food-chain cold start and Step 4 paid runs are pending user review. The earlier approved food-chain video was a checkpoint recovery. Full suite log on motion-data: /tmp/phase2b-all-final.log.

## 阶段 2B 空目录实测

代码 faebf9d。服务器 runs/step4-mvkJlU 下五题独立输入英文目标，时长 18 秒，自动路线，每题文本调用预算 45。五题均产出事实表和分镜。下表命中数统计分镜显式登记的 Harness 原型。视觉审核使用 qwen3.8-flash，关闭深度思考。

| 任务 | 镜头 | 命中 | 最终状态 | DeepSeek 调用 | 通义调用 | 已知 Token | 草稿 SHA-256 |
|---|---:|---:|---|---:|---:|---:|---|
| blink-reflex | 2 | 0 | VIDEO_CANDIDATE | 29 | 5 | 183700 | 6617e98bcc6d8e3e17db6ddf9926b7d88da92b050481a4c50c35f3e15f37d838 |
| diffusion | 2 | 0 | RENDER_FAILED | 34 | 2 | 199483 | — |
| food-chain | 3 | 0 | RENDER_FAILED | 27 | 3 | 93851 | — |
| osmosis | 3 | 0 | VIDEO_CANDIDATE | 39 | 11 | 368820 | ea7a29046fc966820415ae7a3a4ad51b0289edbf7f0aca325a9696cbf7b52379 |
| pupil | 3 | 0 | RENDER_FAILED | 36 | 2 | 187543 | — |

原始规划输出缺少镜头原型，正式调度转入旧路线。首次启动的输出父目录阻止低权限渲染用户穿越，运行中已修正目录访问并验证。食物链素材兜底另缺万相工作区配置。该批次包含环境故障，不能据此估计插件渲染质量。下次先在低权限环境预检路径与提供方配置，并验证实际规划器对原型字段的输出。尚未满足 12 题评测启动条件。

分镜接缝验收。阶段 A 读取 step4-mvkJlU 的五份冻结事实，仅调用文本规划与独立审核。seam-locked-9MGN3s 的食物链 2 镜、瞳孔 3 镜、扩散 3 镜、渗透 2 镜通过；眨眼修正宏观尺度与自然视频审核规则后在 seam-audit-JeJlet 通过 2 镜。合计 12/12 对应预期注册原型，结果来自两批运行。

阶段 B 使用私有配置和已通过实际 UID 探针的新目录 runs/seam-e2e-j1Vep6。食物链和眨眼的事实及分镜通过，各 3 镜正确进入 Harness。两题均在候选建立前因工具参数和内部描述重复要求原型字段而停止，状态 RESUMABLE，分别消耗 22 次调用 / 73,376 Token 和 26 次 / 92,847 Token。扩散取证未获独立事实批准，21 次 / 49,645 Token，release_status 为 RENDER_FAILED，实际阶段是 research。三题均无通过 L0/L1 的候选或成片哈希。已让工具从经分镜校验的外层参数补齐内部原型字段，定向离线测试通过。修复后的空目录成片率待复测。

## Producer and evidence retrieval verification (2026-12-08)

Fresh batch `producer-recall-m5mr49fy` used independent English requests. All three froze evidence and storyboards. Diffusion retrieved both OpenStax Passive Transport chapters. No full video released. After normal checkpoint resumption diffusion shot 2 passed L0 and L1. Shot 1 failed region-side validation. Food chain had no rendered candidate (sprite rejection and unknown draft entity). Blink had two capability gaps: its frozen board asked for a continuous anchored occluder that the two attempted modes could not draw. Its last shot was returned for revision and the subsequent candidate passed L0 and did not receive L1 before the producer stopped. Candidate hashes and contact sheet paths are in candidate_index.json in the server batch. No manual approvals.

Producer now sees the declared schema and saved-draft state, receives field-level feedback, and stops on repeated unsuccessful calls. Visible inherited flow edges are supported. Textbook discovery preserves the agent query and uses publisher index terms. Long empty literature searches retry with a shorter query. An unavailable encyclopedia route is recorded for subsequent tool selection. The full suite before acceptance passed 449 tests; six focused tests passed after the subsequent region-side diagnostic and retrieval status corrections.


## 2026-12-08 — Visual repairs and fresh acceptance

Baseline d2d2be9. The previous grass reviews rejected broad leaves/root shape and intersecting negative spaces respectively. Both replies were valid JSON. The previous manifest writer only persisted approvals. Review now accepts natural gaps, saves rejection diagnostics and binds previews by hash. Node lookup accepts ID/name, and regeneration can start without an approved predecessor. L1 and sprite format errors get one metered retry. The curtain retains an anchored open cap. Two permeant regions can exchange particles without a membrane.

Full regression: 456 passed, one audioop deprecation warning. The initial run had one obsolete mock response; the corrected reference-image test passed before paid runs started and the complete confirmation run ended green. Batch visual-repairs-dd85o5ds, 18 seconds per task. Food chain: two research rounds, three flow scenes, all rendered; concerns included edge timing and pulse visibility. Blink: one research round, four curtain scenes, middle two independently approved; first and last returned. Diffusion: two research rounds, first open-medium scene returned for missing region labels, second failed label layout (28px). The two-region no-membrane route passed offline composited L0; no live candidate used that route. All three tasks RESUMABLE, no released whole movie. DeepSeek/Qwen/Wan counts and total tokens: food 34/9/0 281805, blink 39/10/0 333785, diffusion 31/3/0 219140. Three format retries. Scientific and publication gates remain in force.


## 2026-12-08 — Compact producer context and visual conventions

Batch context-conventions-n56b6cuz, baseline c8affd2. All 460 offline tests passed before the fresh three-topic run. The director selected two scenes per topic. Food chain: first draft validation stopped, second passed L0/L1. Blink: both scenes passed L0 and received REVISE; later second-scene candidates passed L0 without final L1. Diffusion: neither draft rendered after repeated field-mode, process or conservation errors. All three release_status values were RESUMABLE. No approved whole movie.

Total tokens (previous/current): food chain 281805/69469, blink 333785/149425, diffusion 219140/75572. DeepSeek/Qwen/Wan calls respectively 17/5/0, 29/5/0 and 18/2/0. Producer prompt tokens and calls were 115904 over 33 calls versus 448168 over 58 previously. Comparisons include changes in shot count and early stops. The runtime projects only the model-facing state; review and rendering use full contracts. Independent visual review and planning receive registered conventions. The inherited-edge pulse was verified on decoded Manim frames.


## 2026-12-08 — Batch validation and independent review

All 464 offline tests passed. Three plugins return numbered errors for independent checks, normalize optional fields and expose four validated examples. The producer receives the selected plugin examples and prioritizes L1 immediately for passing renders. Runner unchanged from 476926c.

Fresh batch batch-validation-6e4vlc8o. Each topic produced two scenes. Food chain scene 2, blink scene 1 and diffusion scene 2 passed L0 and L1. All five candidates passing L0 received L1. Food scene 1 was returned for premature transfer, blink scene 2 for a separate nested cornea outside the two-layer drawing convention, and diffusion scene 1 failed three L0 checks. All tasks RESUMABLE. No approved whole movie. DeepSeek/Qwen/Wan calls and tokens: food 29/8/1 141351, blink 24/6/0 181972, diffusion 28/4/0 129113. Total 452436 versus 294466 previously.


Producer follow-up: the first four failed draft saves per wake-up have a separate allowance. Further failures count toward the normal budget. Successful saves echo storyboard and event windows. L0-passed candidates are submitted directly to L1 when the per-scene Qwen review quota permits, including at the last step. Offline regression covered 467 cases. Five rendering tests required a serial rerun after parallel execution failures. No new live batch in this follow-up.


## Particle rendering and visual-convention verification

Batch surgical-validation-co2j1oda. Shared grid slots and color validation passed all three archived diffusion first-shot L0 replays; 32 particles were recovered at each endpoint, with temporary merges during transport. The director and critic now give the registered cover abstraction explicit priority. Previous flow validation errors were two missing role activations, two starts at 1.0 and an unconnected subject. Sandboxed test subprocesses already use isolated working directories; concurrent launches share a UID process limit and are now serialized during parallel tests. Four pytest shards passed 468 tests without retries.

Three fresh lessons, two scenes each, all scenes reached L0 PASS. Food chain scene 2 alone passed L1. Food and blink returned RESUMABLE with revised candidates pending review. Diffusion scene 1 review returned malformed output, with the scene quota exhausted on official resume. Scene 2 was returned for insufficient visible random movement. No released movie; the 12-topic benchmark remains gated. Known tokens food 137607, blink 144341, diffusion 136828. No Harness changes.


## 2026-12-09 — Four closure fixes

Full regression: 470 passed across four shards after updating the previous quota assertion. Runner unchanged. Fresh batch closure-validation-vypi4cd7. Food chain and blink each passed L0 and L1 on both scenes; both cuts require review. The food-chain labels reset at the incoming cut, and the closing indicators disappear as the blink switches to opening. Diffusion produced two L0-pass/L1-revise candidates per scene; review flagged spatial distribution, boundary depiction, visible exchange and labels. All six scenes reached L0; four received L1 approval. No complete release. Known tokens and DeepSeek/Qwen/Wan calls: food 88984 (20/8/0), blink 96925 (14/6/0), diffusion 196396 (31/7/0).


## 2026-12-09 — 前向状态继承、跨镜返修与连续介质

基线 c27ab9d，离线并行回归 475 项通过。切点退回只重开报告指向的镜头，持久化失效指纹和返修轮次，重新通过逐镜双审后再审核切点。断点测试验证 L0 后重启只补审、未指责镜头复用。两种无膜双区室共享同一底色和外边框。

空目录批次 cut-validation-db3i2p2j。食物链两镜均双审通过、首次切点审核通过，发布 final_video.mp4，SHA-256 93db91cae3b57b753b75fc950fb418a7af730ffe8528af191ca328451ac8b43d。眨眼与扩散各两镜，均为首镜两次 L0 通过而 L1 退回、次镜双审通过。前者连续无进展停止，后者由代理声明能力缺口。两题发布状态 RESUMABLE。三题实际切点返修次数均为 0。DeepSeek/Qwen/Wan 及已知 Token 分别为食物链 17/8/1 71015、眨眼 25/7/0 175681、扩散 20/5/0 124487。本轮真实运行成片 1/3。

## 2026-12-09 - Review timing, identity and particle distribution

Baseline 3fb4a7c. Registered timing is expressed in seconds in the L1 prompt. Each live L1 response recorded 512 reasoning tokens. Identical videos reuse the final verdict under the same storyboard hash. Both rooms draw from independently shuffled, column-stratified slots for net transfers. Macroscopic phase arrows are optional. Gradient species and both labeled aperture structures require labels. Delayed auxiliary dots appear with their labels.

Offline validation: four concurrent pytest shards passed 127 + 131 + 128 + 96 cases. Three further tests for old SQLite migration and the actual request parameters for both review types passed independently. No paid API calls in regression.

Fresh two-goal batch: /root/autodl-tmp/code2biovideo/runs/review-units-4dfh96b9 (18 seconds, budget 45).
- Blink: first shot L0/L1 PASS; second shot L0/L1 PASS twice, including the targeted cut repair. Final cut PASS and VIDEO_APPROVED. File blink-reflex/final_video.mp4, verified SHA-256 3f77422a2d3d7e4537756ed0e65cfc763f6992b40c1d6d30c7ea1e9ca754c75c. DeepSeek 19 calls / 96787 tokens; Qwen 7 / 41617; total 138404.
- Diffusion: first shot L0 PASS and L1 REVISE twice on distinct hashes. The first review requested the storyboard hexagon instead of the rendered circle; the second cited the high-left condition label after concentrations equilibrated. Second shot L0/L1 PASS. Producer step budget exhausted on the first shot; no cut or approved movie. Final status RESUMABLE. DeepSeek 23 calls / 111192 tokens; Qwen 5 / 26672; total 137864.

## Grounded and natural plugin acceptance (2026-12-09)

Baseline 3e4fb38, refactor/evidence-to-video. The natural_motion plugin shares the harness ledger, L0/L1 and cut assembly. An inherited natural opening is extracted from the hash-verified clean raw video of an approved preceding shot. Grounded aperture shots bind a reviewed baseplate and normalized anchor rectangle. Compiling without an asset retains vector semantics. Spatial gradients declare supported shapes and require an explicit final equalized state in the planning prompt. CLI render_strategy is saved with the task.

Four offline pytest shards passed 97 + 151 + 127 + 125 = 500 cases. Mock services cover two natural shots and a mixed course. Grounded L0 accepts all four modes and rejects reverse, freeze and drift examples. Live testing found an unnormalized Wan color code and a contradictory natural archetype/route pair; both have regression coverage. No topical production routing.

Fresh batch: /root/autodl-tmp/code2biovideo/runs/grounded-natural-3sbg3n2a. Independent 18-second tasks, DeepSeek limit 45 each. Diffusion and natural motion recovered in their original task directories. A second fresh grounded run was authorized.
- diffusion: 10s + 8s, both L0/L1 PASS. First shot's initial L1 submission and format retry returned an empty list; the same clip passed upon official recovery. Both shots approved on their first rendered candidate. Cut PASS, no repairs. VIDEO_APPROVED, diffusion/final_video.mp4 SHA-256 5f41ce78ba84d559c10f6e7a4e18981749bda3ef3ed39b27cd05f5c406449472. DeepSeek 25/105280 tokens, Qwen 7/38440.
- blink-A: baseplate transport rejected literal HEX before provider submission, no candidates. RESUMABLE. DeepSeek 29/136253, Qwen 2/5579, Wan 0.
- blink-A2: two Wan images. The first review returned malformed structured output; the second hit Qwen HTTP 403 insufficient_quota. No bounding box approval, no measured clip, no cut. RENDER_FAILED. DeepSeek 22/77339, Qwen 4/7448, Wan T2I 2, I2V 0.
- blink-B: original planning conflict recovered. Both shots use natural_motion. Three opening images were rejected for not matching the closed opening or for anatomy. The first scene reached its T2I allowance; another opening review on scene 2 reached Qwen HTTP 403 insufficient_quota. No I2V, L0, L1 or cut. RENDER_FAILED. DeepSeek 28/137568, Qwen 6/15345, Wan T2I 4, I2V 0.
- Provider reports free-tier-only quota exhausted. Before resuming verify account availability and reconcile outstanding PLANNED calls against saved provider receipts. Budget and artifact protections stay in force. The A/B motion comparison and candidate L1 first-pass rates remain unmeasured. No fallback clips were substituted.
- Batch delivery/audit.json records full paths, checksums, candidate reviews and contact sheets. delivery/blink-static-comparison.jpg shows the raw generated stills. The A images have identifiable external eye contours, but also contain unwanted arrows or leader marks. B includes mismatched opening poses and inconsistent anatomical presentation. Neither arm produced approved moving footage.

## 2026-12-09 — Omni blink comparison

Final offline regression across four shards: 97 + 152 + 127 + 125 = 501 passed. Qwen model qwen3.8-omni-flash returned reasoning tokens on L1 with thinking enabled. Batch: /root/autodl-tmp/code2biovideo/runs/omni-blink-d_wj8ytc. The two clean, single-goal automated arms both stopped before a rendered candidate; the completed 18-second comparisons used operator-guided asset selection and production against each arm's frozen storyboard. A/B first-pass numbers below refer to the first completed L1 review of each shot during recovery.

- Grounded A: both shots pass the corrected decoded L0. L1 REVISE on closing, PASS on reopening (1/2 first pass). The closing-shot contract asks for a blue corneal reference and its leader, while the approved illustration shows a brown iris beneath the overlay. No cut review. RESUMABLE. Two-shot delivery/A/candidate_preview.mp4 SHA-256 c1f228759d4617b9532aed335ff9c5cc5badffdf39537f89ead9c517fa5d13d6. In this batch DeepSeek 24 calls / 120580 tokens, Qwen 10 / 31611, Wan T2I 5 images, I2V 0.
- Natural B: L0 and L1 PASS on both shots (2/2 first L1). Shot 2 inherited the clean final frame. Initial cut REVISE mentioned a missing intermediate opening pose. The incoming evidence board now contains the midpoint of each state. Review of the identical movie with the improved evidence passed. VIDEO_APPROVED. B-guided/final_video.mp4 SHA-256 13a176df09fabef9226ded9ed428ef613d94c67a9155bee06a39b80e7d284087. In this batch DeepSeek 33 / 121937, Qwen 16 / 57459, Wan T2I 6 images, I2V 2 clips totaling 10 provider-generated seconds.
- The cost totals include each clean automated run and guided recovery. Separate diagnostic reviews of the previous batch used 2 Qwen calls / 3121 tokens for A assets and 4 / 6268 for B. delivery/audit.json contains scene and review records. delivery/unlabeled-original-framing.mp4 preserves both compositions; delivery/A-left_B-right.mp4 enlarges A's anatomical detail. The derived comparison clips have no release status. Previous diffusion approval and SHA are recorded above.

## 2026-12-09 — Cross-sections and automatic mixed teaching trial

- Frozen production commit e28d0be, four-way offline regression 130 + 103 + 162 + 118 = 513 passed. Batch /root/autodl-tmp/code2biovideo/runs/cross-section-g4wulqy8. One automatic launch per goal from a new directory, auto route, 15 seconds, 75 text-call cap, qwen3.8-omni-flash. No manual assets, edits, resumes or repeat submissions.
- Previous B diagnosis: all five T2I submissions returned successfully. Opening reviews v6_020/v6_024/v6_043 rejected whole-frame dark-margin framing even though baseline and morphology passed. v6_036 also rejected a visibly incorrect baseline; v6_028 returned an empty JSON array. Scene 1 stopped after two steps without progress; scene 2 requested an unavailable approved continuity frame. New generation and review share in-context natural framing, fixed camera and same-image structured review retry.
- Valve: 1 evidence round, no frozen storyboard. Director selected hinge_valve_aperture but also a contradictory mixed-route flag. Audit rejected a three-shot proposal with two gates and a generic freeform-conduit requirement. RENDER_FAILED during planning. DeepSeek 25 / 249194 tokens, Qwen 7 / 34626, Wan 0.
- Pore: 2 evidence rounds, no frozen storyboard. Planned natural view of a microscopic mechanism repeatedly failed structural validation. RENDER_FAILED during planning. DeepSeek 15 / 93078, Qwen 1 / 2334, Wan 0.
- Osmosis: 3 evidence rounds. Scene 1, 8 s spatial_gradient/selective_membrane, L0 PASS, L1 REVISE: two static compartments did not show the contracted plant wall, vacuole shrinkage and plasma membrane displacement. Scene 2, 7 s natural_motion, L0/L1 PASS on first rendered candidate after 1 T2I and 1 I2V (5 generated seconds). A real potted plant and supporting environment are visible; of three scale estimates only the opening-to-midpoint pair had sufficient matches (1.0002). Frozen order was diagram then natural, opposite to the desired teaching order. RESUMABLE. DeepSeek 33 / 198076, Qwen 8 / 39504. No course reached cut review or produced a released movie. See delivery/audit.json for frozen evidence and candidate hashes.
- Follow-up change after the paid trial: the director declares one selection rather than a primary plugin plus a conflicting boolean. Auto plans are validated against their selected route, shot order and duration. The manifest distinguishes single-gate flow from complex conduits and particle redistribution from deformation of compartment walls. The recorded single-run observations above remain the paid evidence.
- Final post-trial offline regression: [135, 103, 162, 118], 518 passed across four shards.

## 自动分镜死锁回归与三题验收

基线 ea274fe。四组离线测试 143 + 110 + 142 + 128 = 523 通过。runner.py 零改动。批次 runs/plan-deadlock-6k532zss，三题各一次空目录 auto 运行，15 秒，75 次文本调用上限。全部取证一轮，renderer_suitability 零调用，均未进入跨镜审核，无发布成片。

- 静脉瓣 RESUMABLE。4 秒自然镜首帧未通过；5 秒和 6 秒 hinged_valve 均通过 L0，前者 L1 回包格式错误中断，后者因肌肉标记和示踪粒子与分镜不符退回。DeepSeek 33/198089，Qwen 5/39964，文生图 1，图生视频 0。总 Token 238053。
- 气孔 RESUMABLE。5 秒自然镜双审通过；5 秒 paired_pore 两次 L1 退回；5 秒末镜最终用了 curtain_cover，三次候选均 L0 通过、L1 退回。DeepSeek 48/324105，Qwen 8/61188，文生图 1，图生视频 1。总 Token 385293。
- 萎蔫 RENDER_FAILED。在规划阶段正确提出了先观察后解释，但机制镜多次要求两区室原型画出嵌套结构，最后未冻结分镜。DeepSeek 24/308889，Qwen 2/4282，万相 0。总 Token 313171。完整成本分布与候选结论见批次 delivery/audit.json。

## 注册插件规划与剖面验收

批次 `plugin-fast-rloku2wh`，代码 `71de7f6`，基线 `6c22a5d`。四组离线回归分别通过 151、116、147、118 项，共 532 项。三题各在空目录以自动路由运行一次，时长 15 秒，文本调用上限 75。三题最终均为 RESUMABLE，均未进入跨镜审核。

| 题目 | 镜序与审核 | 规划 Token（上轮 → 本轮） | 全片 Token（上轮 → 本轮） |
|---|---|---:|---:|
| 静脉瓣 | 7 秒首镜草稿因示踪标签和时窗校验停滞。8 秒闭瓣镜第 3 个候选 L0、L1 均通过。 | 95,549 → 24,294 | 238,053 → 133,973 |
| 气孔 | 8 秒开孔镜 4 个候选均未通过 L0。7 秒闭孔镜未生成有效候选。 | 93,509 → 60,372 | 385,293 → 189,033 |
| 萎蔫与渗透 | 5 秒自然观察镜双审通过。10 秒双区室机制镜通过 L0，L1 指出末段缺少分镜承诺的较小向外净通量箭头。 | 290,443 → 85,510 | 313,171 → 190,416 |

规划统计包含导演选择、分镜生成、审核与修复。完整用量与逐候选审核记录存于 `runs/plugin-fast-rloku2wh/delivery/audit.json`。

## 中央孔隙测量、净流箭头与三题自动验收

代码 1ff0928，基线 bebdae1，批次 `plugin-aperture-4kyr5xtq`。四组离线回归 [151, 116, 147, 122]，共 536 项通过。paired_pore 合成实帧闭合与完全打开的测量分别为 0.011 和 1.011。箭头 normal 与 small 档均经过合成实帧回归。
三题各从空目录以自动路由运行一次，时长 15 秒，文本调用上限 75，Qwen 使用 qwen3.8-omni-flash。

- 静脉瓣 RENDER_FAILED。分镜审核退回额外的漏闭与反向穿流镜，未冻结分镜。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 29 次/177332 Token, qwen 1 次/2384 Token，总 Token 179716。
- 气孔 RENDER_FAILED。分镜选用固定区室的梯度插件，却要求几何开合，且开孔镜的因果状态写成孔隙缩窄，未冻结分镜。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 35 次/272080 Token, qwen 2 次/4823 Token，总 Token 276903。
- 萎蔫与渗透 RESUMABLE。scene_01 5s natural_motion（L0 PASS / L1 PASS，最终 APPROVED）；scene_02 10s spatial_gradient（草稿的迁移方向与两侧计数变化未通过校验，无候选，最终 STOPPED_BUDGET）。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 28 次/159360 Token, qwen 4 次/12502 Token, wan_t2i 1 次/0 Token, wan_i2v 1 次/0 Token/5.0 秒，总 Token 171862。

完整验收记录见 `/root/autodl-tmp/code2biovideo/runs/plugin-aperture-4kyr5xtq/delivery/audit.json`。

## 教材取证范围与 V6 插件规划复测

代码 7b76f86，基线 83db936，批次 `scope-stability-m9_1ow3l`。四组离线回归 [149, 112, 165, 118]，共 544 项通过。runner.py 零改动。
三题各从独立空目录以自动路由运行一次，时长 15 秒，文本调用上限 75，Qwen 使用 qwen3.8-omni-flash。

- 静脉瓣 RESUMABLE。取证 1 轮动作、1 轮事实审核，冻结事实引用 2 个 OpenStax 章节。同批段落做了 1 次仅范围修订，共 2 次 fact_review。scene_01 8s hinged_valve（L0 FAIL / L1 未送审, L0 FAIL / L1 未送审, L0 FAIL / L1 未送审, L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）；scene_02 7s hinged_valve（L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 36 次/188428 Token, qwen 4 次/27081 Token，总 Token 215509。
- 气孔 RESUMABLE。取证 1 轮动作、1 轮事实审核，冻结事实引用 2 个 OpenStax 章节和 1 篇随教材检索返回的预收录期刊摘录。scene_01 8s paired_pore（L0 PASS / L1 REVISE, L0 PASS / L1 REVISE, L0 PASS / L1 REVISE, L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）；scene_02 7s paired_pore（L0 PASS / L1 REVISE, L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 33 次/230378 Token, qwen 6 次/52219 Token，总 Token 282597。
- 萎蔫与渗透 VIDEO_APPROVED。取证 1 轮动作、1 轮事实审核，冻结事实引用 3 个 OpenStax 章节。scene_01 5s natural_motion（L0 PASS / L1 PASS，最终 APPROVED）；scene_02 10s selective_membrane（L0 PASS / L1 PASS, L0 PASS / L1 PASS，最终 APPROVED）。跨镜报告 2 份（scene_01/scene_02:UNMEASURED, scene_01/scene_02:PASS），返修 1 次，首轮审片未返回结构化结果，系统重制入镜后复审通过。deepseek 20 次/79336 Token, qwen 8 次/41971 Token, wan_t2i 1 次/0 Token, wan_i2v 1 次/0 Token/5.0 秒，总 Token 121307。
  成片 `/root/autodl-tmp/code2biovideo/runs/scope-stability-m9_1ow3l/osmosis/final_video.mp4`，SHA-256 `0c1fe5b26e1cd3b6a2fa2de5e4179a063402628f20c98a0bef4ebdd476a0328b`。

三题均未调用 search_literature。静脉瓣 L1 仍退回示踪与标签呈现，气孔 L1 仍要求原型不具备的嵌套液泡与跨界水粒子。完整验收记录见 `/root/autodl-tmp/code2biovideo/runs/scope-stability-m9_1ow3l/delivery/audit.json`。

## 开合原型与跨镜格式重试验收

代码 dc34bdd，基线 fda667a，批次 `hinge-closure-l3vs32hw`。四组离线回归 [149, 112, 168, 123]，共 552 项通过。runner.py 零改动。
两题各从独立空目录以自动路由运行一次，时长 15 秒，文本调用上限 75，Qwen 使用 qwen3.8-omni-flash。

- 静脉瓣 RESUMABLE。取证 1 轮动作、1 轮事实审核，冻结事实引用 2 个来源。scene_01 8s hinged_valve（L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）；scene_02 7s hinged_valve（L0 PASS / L1 PASS，最终 APPROVED）。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 25 次/125397 Token, qwen 3 次/23778 Token，总 Token 149175。
- 气孔 RENDER_FAILED。取证 2 轮动作、2 轮事实审核，冻结事实引用 4 个来源。未进入逐镜制作。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 20 次/114647 Token, qwen 1 次/1559 Token，总 Token 116206。

完整验收记录见 `/root/autodl-tmp/code2biovideo/runs/hinge-closure-l3vs32hw/delivery/audit.json`。
静脉瓣两镜首个候选均通过 L0，首镜 L1 仍要求在开瓣前显示示踪点，次镜双审通过。气孔在分镜阶段耗尽重试，最后一次返回了 63 字符的转场提示，超过 60 字符上限。两题均无获批成片。跨镜格式重试及耗尽后保留原候选由离线集成测试覆盖。

## 转场提示规范化与瓣叶保持窗验收

代码 a25ba06，基线 157075f，批次 `cue-valve-ih5q2vkp`。四组离线回归 [149, 112, 168, 130]，共 559 项通过。runner.py 零改动。
两题各从独立空目录以自动路由运行一次，时长 15 秒，文本调用上限 75，Qwen 使用 qwen3.8-omni-flash。

- 静脉瓣 RESUMABLE。取证 1 轮动作、1 轮事实审核，冻结事实引用 2 个来源。scene_01 8s hinged_valve（L0 PASS / L1 REVISE，最终 STOPPED_BUDGET）；scene_02 7s hinge_valve_aperture（无候选，最终 STOPPED_BUDGET）。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 24 次/119739 Token, qwen 3 次/16275 Token，总 Token 136014。
- 气孔 RENDER_FAILED。取证 1 轮动作、1 轮事实审核，冻结事实引用 2 个来源。未进入逐镜制作。跨镜报告 0 份（无切点结论），返修 0 次。deepseek 6 次/13033 Token, qwen 1 次/1409 Token，总 Token 14442。

完整验收记录见 `/root/autodl-tmp/code2biovideo/runs/cue-valve-ih5q2vkp/delivery/audit.json`。
离线解码实测闭合 0.000、进入全开保持窗 0.968、保持结束 0.983，三条泳道和保持期激活环均通过。静脉瓣首镜 L1 指出瓣叶标注引线穿过管壁，次镜因草稿缺少可观察变化停在绘制前。气孔选型正确标记为非宏观观察，但选型模型返回了字符串 "null"，未通过注册原型校验。两题均无获批成片。

## 封板基线与 10 题评测工具

基线 1ee5d0d。四组离线回归 133、151、128、168 项，共 580 项通过，零失败、零付费 API 调用。runner.py 与基线一致。选型容错、固定排版审片降级、草稿壳键清理与三类保持镜均有回归测试。

服务器现有 117 主题通用题库、教学动作两题配置和 V4.3 实验记录。任务附件未附具体十题清单。本版 benchmarks/bio_10_suite.json 复用已有验收目标并补充四类注册插件覆盖，覆盖字段只作为评测元数据。scripts/run_benchmark.py 使用原有 V6 CLI，分批运行保留同一配置的已记录题目，输出汇总 JSON 和 Markdown。报告生成使用模拟运行验证，本轮未实跑十题。

## 原语自进化离线基线

冻结原语体系基于 b0249dc，服务器分支另含 971668d 的评测题单提交。四组离线回归 160、135、147、152 项，共 594 项通过，0 付费 API。runner.py 零改动。实测 Linux 沙箱允许编译、合成与像素审计，拒绝冻结和反放对照。合成源码仅在沙箱内执行。默认注册仅开放通过哈希校验的 Core。

### 真实合成验收

批次 `runs/primitive-evolution-t4acu5m8`，执行提交 `bd1dd53`。以 DNA 半保留复制失败目录提炼 LAYOUT_CONFLICT 缺口，拓扑匹配判定 CREATE_NEW，最相近现有原语为 flow_chain。DeepSeek 6 次调用、34,638 Token，包含 1 次匹配与 5 份候选（4 轮修复）。候选提出 duplex_split_semiconservative 系列名称。首版因 getattr 被拒，后续候选因 EXAMPLE_SPEC.archetype 缺失或与 NAME 不匹配被拒。未执行真实候选沙箱，未写入 staging，未启动两题制作或晋升。交付包为该批次 primitive-evolution-logs.zip。

按原始失败响应修正门禁报错与作者提示，明确指出实际与预期的 archetype 字面量。该修正经四组离线回归 160、135、148、152 项，共 595 项通过，0 付费 API。原真实批次用完四轮修复，未另开合成批次。

## 示例自引用对齐与 DNA 原语真实合成复测

2026-12-10，分支 `refactor/evidence-to-video`，基线 `02b00b9`。提交 `aa232c4` 在完整 AST 门禁前，只同步字面量示例的 `archetype` 与合法 `NAME`；沙箱和登记读取相同字节。保留其余字段校验、原始 AST 门禁及 `harness/runner.py`。离线回放发现，历史四份自引用失败候选经对齐后分别暴露一份字段白名单缺失、三份自测调用缺失。四组零付费 API 回归 160、135、149、152 项，共 596 项通过。

实测沿用冻结的 DNA 复制失败证据 `runs/dna-replication-b0249dc-4kjferzg/lesson`。两批均判定拓扑需新增，最相近已有原语为 `flow_chain`。

- `runs/evolution-alignment-8wvv5_i1`，提交 `aa232c4`。DeepSeek 6 次、32,503 词元，含一次拓扑匹配及一次初稿加四轮修复。五份候选因 `VISUAL_CONVENTIONS` 为字典被拒。
- `runs/evolution-typed-sdk-lewclr0n`，提交 `e8df0f0`。作者提示补清元数据字面量类型与自测要求。DeepSeek 6 次、43,013 词元，含一次拓扑匹配及一次初稿加四轮修复。五份候选代码均满足元数据检查，两份自测缺少显式 `render`，其余分别使用禁止的 `getattr`（两份）和 `vars`（一份）。五份自测均缺少显式 `render`，其余违规仍由 AST 门禁独立拦截。

合计 DeepSeek 12 次、75,516 词元，传输重试 0。两批均停在合成门禁，沙箱视频实测 0 次、暂存与核心新增 0 项，两题空目录验收均未启动。完整记录见第二批的 `evolution-audit.json` 与 `evolution-delivery.zip`。


## 三层原语进化重构

基线 `36d0635`。拆分结构化清单、宿主机装配与可信一致性检查，全部生成逻辑只在 Linux 沙箱执行。宿主机统一验证带标签的示例、正常视频 L0 和像素审计，以及冻结、倒放、舞台擦除的拒收结果。登记与发布继续绑定源码及成片哈希。runner.py 沿用基线。定向回归 20 项通过，含真实沙箱正常与弱审计两个夹具。多层字幕在沙箱内使用单线程输入解码，适配低权限账户的进程限制。

四组完整离线回归 160、135、153、152 项，共 600 项通过，零失败、零付费 API 调用。四组输出保存在真实批次的 `reproducibility/offline-tests/`。真实验收仅在本次离线代码推送后启动。

### 真实进化与跨题验收结果

批次 `runs/primitive-conformance-q2lx_fg5`，执行代码 `eb4e65d`，使用原 DNA 复制失败目录。拓扑查重为 CREATE_NEW，最接近 flow_chain。DeepSeek 6 次、47,675 词元，含匹配 1,034 词元、初稿与四轮修复 46,641 词元，传输重试 0。候选自选名称为 `strand_separation_duplication` 和 `strand_pair_separation_duplication`。一次响应额外返回顶层 `type`，其余四份因引入非白名单的 `validation` 或 `scene` 模块被拒。逐轮原始响应、计量和源码摘要保存在该批次。

真实候选沙箱检查、暂存、两题制片及核心晋升均未启动。此次验收未出现新原语上线后的几何或时序失败，因此未触发任务书设定的跨题再进化。

实测结束后的四组最终回归仍为 160、135、153、152 项，共 600 项通过。原语登记表未新增条目，runner.py 与基线一致。最终测试记录见该批次 `reproducibility/final-tests/`。


## 宿主机固定前导代码与响应信封

基线 `6ff3111`。同一份宿主机前导代码生成预绑定符号表、作者提示和装配模块。模型导入的名称、别名均已预绑定且模块未被禁用时，装配器移除语句并记日志。危险模块、越界名称、危险调用和主题硬编码仍由门禁拒收。外层额外字段只记录键名。定向测试 23 项通过，上一批五份冻结模型响应经离线装配和 AST 回放均通过。

四组离线全仓回归 160、135、156、152 项，共 603 项通过，0 失败、0 付费 API。runner.py 与基线一致。批次 `runs/host-prelude-4vc43in8` 的 `reproducibility/offline-tests/` 保存四组记录。


### 真实进化与跨题验收结果

实测批次 `runs/host-prelude-4vc43in8`，代码 `2c7f35e`，复用冻结的 DNA 半保留复制失败诊断。查重结果 CREATE_NEW，最接近 flow_chain。DeepSeek 6 次、34,308 词元，其中查重 985 词元、初稿加四轮自修复 33,323 词元，传输重试 0。

五份模型逻辑均未编写导入语句，全部通过 AST 并进入真实 Linux 沙箱。初稿名为 `strand_separation_duplex`，四轮自修复名为 `semiconservative_duplex_split`。五次契约检查每次约 0.001 秒，依次报告：未定义 `check_fields`、给 `identities` 传入不存在的 `allowed_extra_ids`、标签多于结构、将字符串而非结构字典传给 `identities`、再次使用未定义的 `check_fields`。

契约未通过导致正片、冻结、倒放和舞台擦除全部跳过。登记表未新增原语，DNA 半保留复制与转录的独立制片均未启动，也未达到跨题再进化或核心晋升的前提。完整日志、原始响应及证据保留在服务器批次。

实测后的四组全仓回归仍为 160、135、156、152 项，共 603 项通过，0 失败、0 付费 API。最终测试记录保存在 `reproducibility/final-tests/`。runner.py 与基线零差异。


## SDK 运行时内省、活体范例与双阶段验证

基线 `422c870`。作者提示直接读取宿主机公开调用签名和 CI 验证过的通用双轨范例。阶段 A 执行示例校验、对象编译和首末帧内存绘制，运行时符号或参数错误附相应 SDK 签名。阶段 B 执行正片 L0 及三个视频扰动，只有阶段 A 通过才开始。两阶段独立最多四轮修复，总上限八轮。

四组离线回归 160、135、162、152 项，共 609 项通过，0 失败、0 付费 API。runner.py 与基线一致。批次 `runs/live-sdk-neor5c3w` 的 `reproducibility/offline-tests/` 保存离线记录。


### 真实进化与跨题验收结果

批次 `runs/live-sdk-neor5c3w`，真实执行代码 `127de27`。复用冻结的 DNA 半保留复制失败诊断。查重命中 CREATE_NEW，最接近 flow_chain。DeepSeek 共 6 次、28,534 词元。查重 970，初稿 4,150，阶段 A 四轮修复 23,414，阶段 B 0。

五份候选均通过 AST 并启动真实沙箱。阶段 A 的五份契约检查耗时 0.001、0.002、0.001、0.001、0.001 秒。四份的白名单漏掉宿主注入的 archetype，一份将字段清单用列表传给要求字符串的校验器。末轮候选名为 `semiconservative_duplex_split`。阶段 A 用完四轮限额，阶段 B 未启动。登记表未新增，DNA 复制与转录制片和晋升均未启动。

随后把运行时 SDK 诊断的调用栈回退扩展到名称、属性和类型错误。使用真实批次原封不动的第二份候选做零 API 沙箱回放，装配 SHA-256 与原批次相同，原错误保留，新增精确的 ValidationCollector.check_fields 签名提示。证据位于 `reproducibility/offline-diagnostic-replay.json`。真实批次结论按原始账本报告。

扩展两项 SDK 诊断回归后，四组全仓最终回归 160、135、164、152 项，共 611 项通过，0 失败、0 付费 API。runner.py 与基线无差异。记录位于 `reproducibility/final-tests/`。

## 宿主机信封校验与多态字段声明

基线 `d0cf6a4`。新原语由宿主机验证 `archetype`，载荷验证器只接收业务字段。沙箱适配层恢复持久化草稿和编译所需的信封，继续兼容旧原语的公有校验入口。字段集合同时支持空格分隔字符串和字符串可迭代集合。

定向测试 35 项通过，含双轨范例五项沙箱检查和真实生产沙箱的保存、编译往返。四组全仓离线回归 160、135、168、152 项，共 615 项通过，0 失败、0 付费 API。runner.py 与基线一致。证据位于 `runs/payload-contract-8wc1smbl/reproducibility/offline-tests/`。


### 真实合成与独立重跑

代码 `679d0b2`，沿用冻结的 DNA 半保留复制失败诊断。首批 `runs/payload-contract-8wc1smbl` 调用 DeepSeek 6 次、44,190 词元，阶段 A 四轮修复用 37,547 词元。五份候选通过 AST。阶段 A 依次失败于必需标签缺失、缺少标签槽，以及三次同时可见标签的排版冲突，单次耗时 0.001–0.005 秒。

独立重跑 `runs/payload-contract-rerun-eviym5rl` 使用首轮阶段 A 的结构化失败反馈，保持应用代码和门禁一致。DeepSeek 6 次、47,257 词元，阶段 A 四轮修复用 40,492 词元。五份候选通过 AST，均因对起点式标签事件调用要求结束比例的 `ValidationCollector.window` 而未通过阶段 A，单次耗时约 0.002 秒。末轮候选 `semiconservative_duplex_separation`，未完成注册。

两批均未启动阶段 B，两个制片目录均未启动。登记表仍为空，未晋升核心。调用和候选实测留在各自服务器批次，未手改模型源码。两批合计 DeepSeek 12 次、91,447 词元。

两批实测结束后，四组最终离线回归 160、135、168、152 项，共 615 项通过，0 失败、0 付费 API。runner.py 与基线零差异。最终回归位于重跑批次的 `reproducibility/final-tests/`。


## 宿主机标签、确定性排槽与离线模型分层

基线 `efed754`。新载荷校验器返回可标注 ID，宿主机校验起点式标签及覆盖。排槽器在画面四周预留 12 个槽位，支持方位溢出与按字宽换行，托管标签字框参加 L0 的重叠和越界核验。离线合成与修复可独立指定模型，账本记录实际模型和推理及输出词元。已通过服务商模型列表确认 `deepseek-v4-pro` 可用。

定向回归 41 项，四组全仓离线回归 160、135、174、152 项，共 621 项通过，0 失败、0 付费 API。runner.py 与基线一致。证据位于 `runs/host-labels-uwce21vx/reproducibility/offline-tests/`。


### 强模型真实执行

提交 `93c54b1` 完成离线回归并推送后，从 `runs/host-labels-uwce21vx/initial` 启动真实合成。拓扑查重由 `deepseek-flash` 完成，结果为 CREATE_NEW，候选不属于现有 flow_chain。合成子进程向 `deepseek-v4-pro` 请求并开启推理，制片配置沿用服务器环境。首两次 Pro 响应分别耗时 195.099 和 190.365 秒，各用完 12,288 个输出词元，服务商均标为推理词元，未返回代码。第三次 Pro 请求以 HTTP 402 余额不足结束。账本共 4 条请求，服务商确认的总词元 30,858，含查重 1,380 和两次 Pro 截断 29,478。被拒请求未报告用量。

模型发起 3 次合成请求，后两次是截断后的重试。阶段 A 和阶段 B 修复均为 0 轮。没有候选进入 AST、沙箱、暂存、跨题制片或核心晋升。需账户恢复可用余额后才能继续真实验收。原始响应和名单保存在该服务器批次。

在与全仓测试一致的服务器环境中，另行回放双轨范例的五项沙箱检查全部通过。阶段 A 0.025 秒，正片 7.369 秒，冻结 1.976 秒，倒放 2.333 秒，擦除 2.585 秒。原始测量留在 `reproducibility/offline-exemplar-configured/report.json`。

真实合成后的四组最终离线回归仍为 160、135、174、152 项，共 621 项通过，0 失败、0 付费 API。用户告知已充值后读取服务器当前 API 凭据的余额状态，数次查询仍返回 is_available=false，未启动新的计费请求。


### 新凭据恢复后的强模型与跨题实测

批次 `runs/host-labels-resumed-_tzyasmk`，应用代码 `93c54b1`。新 API 凭据余额可用，仅注入该批次的进程。用 `deepseek-v4-pro` 合成及修复，关闭上一批触及输出上限的推理模式。合成链路 DeepSeek 共 5 次、32,612 词元，Flash 查重 976 词元，Pro 4 次共 31,636 词元。Pro 四次输出合计 12,312 词元，服务商未回传推理明细。阶段 A 修复 0 轮，阶段 B 修复 1 轮，该修复消耗 9,374 词元。另有两次因名称包含主题词在清单门禁退回。

`template_copy_process` 自动进入 staging。SHA-256 `ce9535d8d8619aa11f52016be8934e37a2c1cb4ef8f59b0db84a2f174d868365`。阶段 A 0.028 秒，正片通过 6.901 秒，冻结拒绝 1.482 秒，倒放拒绝 2.197 秒，舞台擦除拒绝 2.466 秒。两题均从空目录以 15 秒和 auto 路线执行。

- DNA 半保留复制 `RESUMABLE`。两镜都选用新原语。第一镜通过 L0，视觉审核 Qwen 拒绝请求，HTTP 403 insufficient_quota。第二镜的制片草稿未满足两种不同颜色的校验。DeepSeek 18 次、60,601 词元，Qwen 2 次 403，无词元回执，跨镜检查 0 次。
- DNA 转录 `RESUMABLE`。前两镜使用 flow_chain，当前候选三次 L0 排版失败。第三镜原先由 flow_chain 生成的三份候选因 L0 排版失败而失效，分镜改为 template_copy_process 后在制作步数上限前未生成候选。DeepSeek 37 次、166,648 词元，Qwen 1 次 403、无词元回执，跨镜检查 0 次。
- 未触发再进化。新原语的当期候选没有产生满足条件的 L0/L1 几何或时序退回。两题没有完整获批视频，原语保持暂存阶段。

登记暂存原语后，四组离线最终回归 160、135、174、152 项，共 621 项通过，0 失败、0 付费 API。`harness/runner.py` 与基线一致。

### qwen3.8-max 续审与跨题再进化

同一批次 `runs/host-labels-resumed-_tzyasmk`。使用 `qwen3.8-max` 继续初轮复制首镜的四个 L0 合格候选，四次 L1 均判 REVISE，共 37,237 词元。原 Flash 请求失败占用了单镜额度，使用标准参数为该检查点增加一次 L1 额度。最新候选退回原因是标签遮挡模板链。该审核反馈作为唯一获准的再进化输入。初轮转录保留原始账本与结果。

再进化由 `deepseek-flash` 查重一次（1,004 词元），`deepseek-v4-pro` 合成一次（8,614 词元）。Stage A、B 修复均为 0 轮。新原语 `semiconservative_strand_separation` 自动暂存，旧原语归档。新原语 SHA-256 为 `687eea3857850215b7476f6a7b6c8550380bf8d0a943aafbc8eee78ca3831527`。契约通过 0.028 秒，正片通过 8.076 秒，冻结拒绝 1.716 秒，倒放拒绝 3.441 秒，擦除拒绝 2.401 秒。

两题在 `re-evolution` 下使用 15 秒、自动路线、全新目录和同一 Qwen Max 配置。

- DNA 复制三镜选用暂存原语，各有一份 L0 通过候选，L1 均为 MORPHOLOGY 且退回。第一镜提前画出新生链，第二镜两套子代双链重叠，第三镜仍有多余链条。DeepSeek 38 次账本记录，共 210,713 词元。Qwen Max 4 次，共 31,011 词元。最终 RESUMABLE。
- DNA 转录三镜选用 flow_chain。第一镜 3 个候选、第二镜 2 个候选均因排版未通过 L0。第三镜 2 个候选通过 L0 后被 L1 退回，最新候选止于 L0 排版。审片要求连续 DNA、转录泡与新生 RNA 的结构关系。DeepSeek 54 次，共 298,869 词元。Qwen Max 3 次，共 21,070 词元。最终 RESUMABLE。
- 两题均未进入跨镜审核和返修，未发布成片。新原语保留暂存状态。其绘制绑定了两套子代和固定分离及合成时序，沙箱用例通过，跨题泛化未获验证。

本轮最终四组离线回归 160、135、174、152 项，共 621 项通过，0 失败、0 付费 API。`harness/runner.py` 与基线一致。结果位于 `reproducibility/qwen-max-tests/`。

## 宿主机行为回放与制片能力核查

以 `fafb359` 为冻结快照。批次 `runs/behavior-contract-0Sk415RR` 的 `replay.json` 记录三支候选的哈希核对后实帧测量。首镜在时间比例 0.50 开始检出 2,531 个越界产物色像素。次镜 0.50、0.75、0.95 检出 32、40、40 个蓝色连通组，超过期望的 2 组。像素碎片计数不能直接当作独立链条数。末镜首采样缺少产物、后续出现超额连通组并发生画面变化。合法异色贴合夹具通过四项检查，同色组中段接触另由独立反例检出。

规划器以结构化能力清单判断核心拓扑能否由同一可用原型表达。已支持五个示例路由均抵达分镜规划，缺失组合机制与接触传递提前返回 CAPABILITY_GAP。固定构图使用既有主舞台裁切，跳过多余的 FFmpeg 扫描。最终四组离线回归为 143、173、150、167 项，共 633 项通过，0 失败、0 付费 API。结果在同批次 `step-a-final/`，`harness/runner.py` 零改动。

### 可控探针实测与分层停机

Step A 已推送 `ae36143`。同批次 Step B 的受信任 SDK 范例通过全部九项检查。真实模型查重 1 次用 1,048 词元，`deepseek-v4-pro` 合成初稿及八份格式修复共 9 次、90,820 词元。最初九份回包因过严的额外能力和辅助颜色限制停在清单门禁。宿主只登记已验证能力，额外颜色进入实际测量后，对同一批保留哈希的回包进行了零 API 重验。按原有阶段 B 四次修复上限，五份候选到达沙箱，均通过契约、正片、冻结、倒放、擦除和子态缺席，均未通过反事实控制、独立组分离及完成态保持。

末个候选 `paired_template_growth` 的装配 SHA-256 为 `57f483bb2b48d42da789f4cc0d5ab3c093da727461b91b2ae7acbe49e66dc69a`。三种声明探针的末帧产品色连通片段为 0、17、18，完成态首末均检出 19 个，期望为 2 个。候选在主轨上叠画连接线，连通组数不能视为独立链条数。无候选进入暂存，原登记内容未改变。10 份真实出站提示词逐份扫描，封存题词匹配 0。依任务门槛，开发两题、封存题和反例的 Step C 真实制片均未启动，无成片或晋升。

收官四组离线回归 143、173、150、170 项，共 636 项通过，0 失败。`harness/runner.py` 和冻结插件源码均与 `fafb359` 一致。完整数字证据记录在同批次 `behavior-contract-results.json`。

## 图层顺序与 Check 7 比较修复

批次 `runs/primary-layer-gate-CQXz27bI`。同开口模式验证参照位置稳定，将产物通道切换与几何模式切换分别记录。跨开口模式检查参照面积和可见变化。SDK 先绘制辅助连接件，再绘制连续主结构，辅助颜色不进入主组计数。超额连通片段沿同轴分布时返回绘制顺序提示。冻结历史三镜 3/3 检出，合法异色贴合夹具 0/1 误杀，受信任 SDK 范例 9/9。四组 Part 1 离线回归为 143、173、150、172 项，共 638 项通过，0 失败、0 付费 API。记录保存在同批次 `part1-tests/` 与 `replay.json`。

### 真实进化与四题分层验收

Part 1 已推送 `ba7c22b`。首次在线合成有两条 Pro 回包，使用了错误的控制字段名，重复修复命中缓存。将宿主的具体字段契约加入反馈并另开运行后，Pro 首轮生成的 `paired_path_separation_growth` 通过 9/9 检查并自动暂存。原语 SHA-256 为 `60f66429ad37e13b381aaf8630c2ba621b2feeba754c237e76e0295ec42237c9`。两轮查重 2 次、2,156 词元，Pro 合成 3 次、25,287 词元。5 份真实出站提示词中封存题匹配 0。新原语的同模式参照 IoU 为 1.0，跨模式实测约 0.567 和 0.564，产物连通组严格为 0、1、2，完成态相似度 1.0。

四题均从独立空目录启动。三道机制题选用新暂存原语。封存题第三镜通过 L0/L1，首镜形态和次镜独立引物停靠未通过。转录两镜有 L0 合格候选，但 L1 退回产物单侧性和形态。传粉题在规划阶段因缺少 `contact_transfer` 返回 CAPABILITY_GAP，制片调用为 0。复制题首次执行遇到 DeepSeek 522。使用同一配置恢复后，第二镜报告 H.264 解码初始化错误。同一 SHA 视频在其它测试结束后单独通过沙箱解码及插件自审。另开空目录隔离复跑，两个镜头均产生 L0 合格候选，L1 仍因配色、配对结构及分镜状态不符退回。原运行、恢复及隔离复跑均保留在服务器批次中。三个正题最终均为 RESUMABLE，均未进入跨镜审核，无整片获批，暂存原语未晋升。

收官四组离线回归 143、173、150、172 项，共 638 项通过，0 失败。代码未改动 `harness/runner.py` 和任何已冻结的原语源码。完整记录为同批次 `primary-layer-results.json`。

## 视觉边界、单侧轨迹与连接件检查

基线 `eaf5665`，批次 `runs/visual-limits-gate-10RWmDtP`。新增机器可读的 `visual_limits` 供选型、分镜、分镜审核及结构修复共用。超量标签在冻结前按原语限制退回。旧快照保持源码不变，使用样例声明的标签容量和保守视觉能力。新原语把视觉边界装配进经哈希校验的模块，同时写入登记项。

宿主新增单通道半区排他和配对连接件留存检查，受信任 SDK 范例 11/11。冻结历史回放仍为三镜 3/3 检出，合法贴合夹具 0/1 误杀。OpenCV 打开及首帧空读最多退避三次，每次失败均释放句柄。最终四组离线回归为 143、173、150、179 项，共 645 项通过、0 失败、0 付费调用，位于批次 `part1-verified/`。首次测试中的旧提示词断言已对齐新上下文。另一次的 Manim 外部库错误在隔离 CPU 核的四组复跑中未再出现。runner 和冻结历史原语源码未动。

### 再进化与四题验收

Part 1 已推送 `a1e0280`。本轮查重 1 次、956 词元，Pro 合成 2 次、19,752 词元。首份提案的名称与已登记原语冲突，第二份通过全部 11 项检查。新原语 `paired_rung_track_growth` 的 SHA-256 为 `345ae73675822af6d41dbe96d3208978cfc6405dd434a8cfb6821fb4a78938ae`。登记边界为一个主参照色、一个产物色、两个托管标签，无额外精灵、画面箭头和自由位移能力。旧暂存原语自动归档，源码保持原样。全部 3 份实际出站合成提示词无封存词匹配。

两个单通道探针的八次采样均在同一侧产生可见输出，对侧为 0 像素。全段分离连接色由 3,528 像素降至 0，局部开口末帧左右侧翼仍分别保留 477 和 478 像素。候选、宿主实测和时长保存在批次 `part2/`。

四题在相同 15 秒设定的空目录启动，按两路并行运行，审片实际响应模型为 `qwen3.8-max`。复制和转录命中新原语，最终均 RESUMABLE。复制第一镜重复未满足颜色互异的载荷校验，另两镜通过 L0 后被 L1 退回。转录第一镜通过 L0，L1 退回开口和单侧产物的时序，第二镜未形成送审候选。转录遇到一次 DeepSeek HTTP 522 后由原配置自动从检查点恢复。封存题选中 flow_chain，第一镜在 L1 退回，第二镜受编译布局阻塞，最终 RESUMABLE。传粉缺少接触传递能力，规划阶段返回 CAPABILITY_GAP，逐镜制片调用 0。三道机制题均未进入跨镜审核，无整片获批、无万相调用、无晋升。本轮正式验收未观察到 H.264 初始化错误。

收官四组离线回归 143、173、150、179 项，共 645 项通过、0 失败、0 付费 API。runner 和冻结历史原语源码与 `eaf5665` 一致。完整交付数据为同批次 `visual-limits-results.json`。

## 镜内分时窗与分镜视觉承诺门禁

基线 `780a0c6`，批次 `runs/delayed-onset-gate-5JBPIzXZ`。开口和产物动作使用各自的归一化窗口。新增 Check 12 在启动前检查静止、产物缺席和连接件保留，完成后检查主轨几何变化和准确的产物组数。SDK 活体范例 12/12，提前启动夹具被拦截，颜色冲突报错包含字段、色值和最小 RGB 通道差。冻结回放为三镜 3/3 检出，合法配对夹具 0/1 误杀。

选型以机制能力为硬门禁，可选箭头等视觉特征只作为匹配候选的排序项。缺少接触传递仍返回 CAPABILITY_GAP。宿主对明确超出 visual_limits 的附加图形承诺强制阻塞修订，哪怕独立审核回包为 PASS。合成查重只看核心，保留名称列表包括暂存和归档。四组先期离线回归 143、173、150、183 项，共 649 项通过、0 失败、0 付费 API。记录位于该批次 `part1-verified/`；runner 和冻结原语源码零改动。

### 真实合成、分镜时间证据与四题验收

先期提交 `c0fe638`。Flash 查重 1 次、1,025 词元，Pro 合成 1 次、10,442 词元。首份生成的 `paired_window_tracks` 通过 12/12，自修复为 0。SHA-256 `ae6cbabaa13204f9ebb84476cb5e7fa8be2e0271033d4c90ffc6a2442a73f267`，旧 `paired_rung_track_growth` 自动归档且源码不变。两份实际模型出站提示词的封存词匹配为 0。Check 12 启动前两帧产物色均为 0，参照 IoU 为 1.0，连接件均为 2,862 像素。完成采样点测得两组产物和 6,240 像素，参照相对初态 IoU 为 0.0。

四题从 15 秒独立空目录运行。复制的两镜均命中新原语并曾逐镜 L0/L1 通过。第一镜自动返修将开口窗口从 [0,.9] 改为 [.375,.5625]，对应 3.0 至 4.5 秒。跨镜审核发现第二镜开场恢复了上一镜已经移除的配对横档，重开第二镜一次且未解决，最终 RESUMABLE。转录也命中新原语，两镜 L0 均通过且 L1 均退回；首镜虽然声明延迟窗口，却给出已张开的初始端点 [1,1]。第二镜未满足局部开口移动和产物颜色要求，最终 RESUMABLE。

封存题规划硬需求为 continuous_track、directed_relation 和 template_guided_growth。可选箭头未作为拦截条件，但当前没有插件同时声明三项核心能力，因此 CAPABILITY_GAP。传粉仍因缺少 contact_transfer 返回 CAPABILITY_GAP。两道规划拦截均没有逐镜制片调用。没有正式获批整片或晋升。复制和转录的逐镜评审以及复制跨镜评审均由 qwen3.8-max 执行。完整机器记录见批次 `delayed-onset-results.json`。

收官四组离线回归 143、173、150、183 项，共 649 项通过，0 失败、0 付费 API。runner 与冻结的历史原语源码均与 `780a0c6` 一致。暂存的新原语未经手工改动。


## 相邻编译镜头接力与草稿预检

基线 `8209191`。同原语的相邻镜头把上一镜已批准的终值、配色和标量控制量交给制作代理和切点返修导演。双端点静态区间配延迟窗在插件执行前拒绝，已有配色区分错误在可用时附安全替代色。离散有向图、独立时序与实物接触的选型依据已明确。规划和审核共享单通道已验证活跃侧及窗口位移上限。登记给 `paired_window_tracks` 补录 upper，来自上一轮 Check 10 的上侧实测，原语哈希沿用 `ae6cbabaa13204f9ebb84476cb5e7fa8be2e0271033d4c90ffc6a2442a73f267`。

四组先期离线回归 [143, 174, 150, 187]，合计 654 项通过、0 失败、0 付费 API。记录位于 `runs/approved-handoff-gTwczrzU/part1-final-verified/`。宿主启动器及冻结原语源码字节与基线一致。

首次复制空目录验收在分镜期返回 RENDER_FAILED，DeepSeek 17 次 / 86,306 词元，Qwen 取证复核 1 次 / 1,213 词元，制片 0 调用。日志定位到两个误拦：将逗号并列禁用列表中的词识别为绘制承诺，以及把固定开口的否定对照识别为滑窗动作。另澄清单通道侧只用于单通道场景，双通道按对应能力核查。原始记录保留在同批次 `first-replication-run/`。

修正分镜误拦后的四组离线回归 [143, 174, 150, 188]，合计 655 项通过、0 失败、0 付费 API。记录位于 `runs/approved-handoff-gTwczrzU/followup-verified/`。宿主启动器及冻结原语源码字节与基线一致。

### 空目录复测结论

首次离线推送 `e42f02d`，654 项通过；修正并列否定、滑窗否定和单通道审查作用域后推送 `cb8e5bf`，655 项通过。首次目录权限预检尚未调用模型，补齐沙箱穿越权限。默认账户一次 DeepSeek 请求返回 HTTP 402，之后使用已授权账户从空目录完成首跑和复跑。回放首跑的八条相关设计文本，修正后误拦为零。

复跑的复制题使用暂存原语，两镜 8+7 秒。首镜的静态端点配延迟窗被宿主拦截，随后多次提交冲突配色以及多余字段、无效端点，最终无进展熔断，L0/L1 未执行。第二镜 L0/L1 均通过，L1 实际模型 qwen3.8-max。DeepSeek 21 次、88,878 词元，Qwen 2 次、8,931 词元，无万相调用。无跨镜审核或返修，发布状态 RESUMABLE。按首题整片获批门禁，本批后三题未运行；没有成片或晋升，登记仍为 staging。冻结原语源码与 runner 均为零改动。完整记录为同批次 `approved-handoff-results.json`。


## 辅助色确定性修正与草稿字段回显

基线 `cc8aefc`。宿主按已批准配色保护主色，在有颜色对比错误时最多两次重验辅助色。复验通过才保存新草稿并写入 `auto_adjusted_colors`。失败保留插件的逐行原始报错。进化原型的精确允许字段和最小示例从经哈希验证的注册信息生成，供首次制作及结构纠错共用。制片工具与制作提示加入构建指纹。

四组先期离线回归 [143, 174, 150, 194]，合计 661 项通过、0 失败、0 付费 API。记录位于 `runs/draft-schema-repair-axsJ4ujo/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

### 真实空目录验收

Part 1 已推送 `bf04e68`。回放上一轮首镜已记录草稿，两份仅配色冲突的轨迹现在通过；静态配延迟与非法字段仍按预期拒绝。首次验收启动引用了上一批的测试目录，在模型调用前停止；修正路径后按空目录启动。

复制题三个镜头为 4+7+4 秒，全部使用 `paired_window_tracks` 并通过 L0。Qwen3.8-Max 对前两镜返回 REVISE，第三镜 PASS。首镜动作早于 2 秒分镜锚点，制作代理保存修正窗后重复提交同一草稿，未重新渲染。第二镜 L1 报告产物轨迹在闭合侧翼出现且未贴合自己的模板，之后的迭代重复了退回候选。合计 DeepSeek 27 次、147,880 词元，Qwen 4 次、25,559 词元，无万相调用。三镜真实首轮制作提示均有 9 个精准字段，本轮真实草稿自动配色调整 0 次。无跨镜审核或返修，整片 RESUMABLE。首题获批门槛继续约束后三题，原语仍为 staging。完整诊断记录位于 `runs/draft-schema-repair-axsJ4ujo/draft-schema-repair-results.json`。

收官四组离线复跑 [143, 174, 150, 194]，共 661 项通过、0 失败、0 付费 API。runner 和冻结原语源码均与基线一致。


## 局部开口内的产物与未渲染草稿推进

基线 `e1ed8f3`。新增 Check 13，在单、双通道局部探针比较左右闭合侧翼与开口内产物像素，并核对单通道局部末帧面积小于全开对照。活体范例沿暴露模板内侧生长。制作上下文列出秒数与归一化状态窗口，新草稿返回渲染指引，重复提交未渲染的有效草稿直接转入现有 L0 工具。

四组先期离线回归 [143, 176, 150, 196]，合计 665 项通过、0 失败、0 付费 API。记录位于 `runs/local-output-gate-96f8IIi0/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

### 13/13 再进化与空目录复测

离线基线提交 `ba66e3c`。冻存原语只在 Check 13 失败。单通道末帧左翼 294、右翼 287、开口 2,593 像素，局部总 3,174 大于全开对照 3,024。活体范例 13/13，单通道末帧两翼 0、开口 2,294，总量小于全开 3,024。历史 `fafb359` 三镜 3/3 检出，合法配对样例 0/1 误杀。

第一次查重返回带子模式的标识，被契约拒收。补充已注册名称格式后用新目录重试。Flash 查重共两次、1,957 词元，Pro 五次、64,371 词元。四轮清单自修后，自动生成的 `paired_local_span_growth` 首次沙箱验证通过 13/13，耗时 34.891 秒。SHA-256 `0dbe77e5abade063176ae5cda9c09207736cb19e6d6d27b0a3f9cc73e7802358`。实际出站共 7 份提示，封存词匹配 0。旧原语已自动归档，冻结源码未变。新原语单、双通道各四个采样点的左右闭合侧翼产物均为 0；开口末帧分别 2,294 和 4,588 像素。

复制题 7+8 秒，两镜都命中新原语，所有候选 L0 通过。首镜 L1 经一轮返修通过。次镜两次因产物配对形态被退回，第三次因标签在 5.714 秒显现而晚于 5 秒稳定状态起点被退回。重复草稿保护在真实运行触发一次并进入渲染。DeepSeek 27 次、159,769 词元，Qwen 6 次、45,084 词元。无跨镜审核或切点返修，最终 RESUMABLE。后三题未越过首题门槛，暂无获批整片，新原语保持 staging。完整数据在同批次 `local-output-results.json`。

生成原语登记后的四组离线复跑 [143, 176, 150, 196]，合计 665 项通过、0 失败、0 付费 API。runner 和全部历史原语源码仍与基线一致。


## 标签起点的镜内校验与跨镜时间隔离

基线 4624b72。宿主在编译图草稿校验前对齐现镜状态、动作和显式标签锚点。分镜可用 events 声明标签起点，导演和制作共享镜内秒数换算。跨镜接力保留终态和已批准配色，制作上下文移除上镜标签事件和归一化动作窗口。沿用通过 13/13 的 paired_local_span_growth，原语源码冻结。

四组先期离线回归 [143, 176, 151, 199]，合计 669 项通过、0 失败、0 付费 API。记录位于 `runs/label-anchor-gate-V4lZPHtv/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

### 空目录验收

先期提交 c3d95da，四组离线共 669 项通过。上一轮实际次镜候选的 0.714286 在 8 秒镜头解析为 5.71 秒，回放在插件调用前拦截，提示 0.6250 对应 5 秒。0.625 和 0.0 两组无显式标签时间合同的对照通过。

复制题 8+7 秒，两镜均命中 paired_local_span_growth，全部候选 L0/L1 通过。次镜两条标签合同相同，均绑定 3 秒，制作参数为 3/7。真实验收无标签锚点校验退回。逐镜成功后，跨镜审核认为次镜入镜缺少 condition_change 承诺的可见提示，返回 REVISE。两次自动返修的第二镜视频 SHA-256 与原候选一致，三次切点流程复用了同一审核报告，仅发生一次跨镜视觉模型调用，最终 CUT_REVIEW_REQUIRED。DeepSeek 22 次、91,564 词元，Qwen 4 次、22,522 词元，L1 使用 qwen3.8-max。后三题按获批门槛暂停。没有获批整片，原语仍为 staging。报告位于 runs/label-anchor-gate-V4lZPHtv/label-anchor-results.json。

真实验收后的四组离线复跑 [143, 176, 151, 199]，合计 669 项通过、0 失败、0 付费 API。runner 和全部历史原语源码仍与基线一致。


## 无缝接续审核与同视频返修去重

基线 6362b89。切点审核现在根据初态、可见动作及入镜帧时序区分镜内演进和显式跳变。账本保留已退回切点镜头的实际视频哈希，返修相同字节无法进入候选或 L1。注册新原语时自动保存 Check 10 实测侧，本轮给已通过一致性检查的 paired_local_span_growth 补录 upper。所有冻结原语源码保持原样。

四组先期离线回归 [145, 176, 151, 201]，合计 673 项通过、0 失败、0 付费 API。记录位于 `runs/seamless-cut-gate-bS0cxoRR/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

### 四题空目录验收

先期提交 0e87b58，已冻结源码。历史次镜三份候选有三个指纹、一个视频 SHA，离线回放恢复出该同视频拒绝集合。首跑复制题遇到两次 HTTP 522，按原预算续跑后在第二镜 L1 停止。首跑 DeepSeek 30 次（含两次 522）、151,875 已记录词元，Qwen 7 次、48,269 词元。

按原教学目标另起空目录，复制题两个镜头均在一次逐镜返修后通过 L0/L1，单次跨镜审核四个维度均 PASS，切点返修 0。Qwen 确认切点延续原姿态，增长发生在次镜时间序列。成片位于 `runs/seamless-cut-gate-bS0cxoRR/part2-retry/dna-replication/final_video.mp4`，15 秒，137,156 字节，SHA-256 `3ef06cd49d6f775d670d608945e573aa90369e5385fb1b87049ac65461fcf071`。

后三题依序完成。转录两镜命中新原语，首镜 L0/L1 PASS，次镜 L0 通过而 L1 退回，RESUMABLE。PCR 两镜同样命中新原语，首镜 L1 退回，次镜通过，RESUMABLE。传粉所需 contact_transfer、particle_adhesion 组合没有匹配原语，在制片前返回 CAPABILITY_GAP。四题重试批次 DeepSeek 74 次、396,718 词元，Qwen 18 次、129,074 词元，不含早前复制首跑。仅一题整片获批，原语保持 staging。完整记录见批次 `seamless-cut-results.json`。

真实验收后的四组离线复跑 [145, 176, 151, 201]，合计 673 项通过、0 失败、0 付费 API。runner 和全部历史原语源码仍与基线一致。


## 几何负能力、冻结前合同门禁及单步重协商

基线 7605f10。宿主给冻结原语补录实际几何和不支持的运动学，规划和审核共用。明确的反向几何冲突独立阻塞分镜冻结。连续两份不同视频通过 L0 后有阻塞性 L1 退回时，账本最多预留一次合同重协商，支持局部措辞修订、能力缺口和保留合同。已有获批复制题作为同哈希晋升证据。

四组先期离线回归 [145, 176, 151, 206]，合计 678 项通过、0 失败、0 付费 API。记录位于 `runs/contract-kinematics-gate-HuLlArvz/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

## 冻结前几何能力门禁与单步重协商实测（2026-12-12）

- `fffca11` 先完成四组离线回归，678 项通过，付费调用 0，随后以三个独立空目录和 `qwen3.8-max` 运行验收。历史合同回放检出 2/2 条不可满足承诺，8 条历史通过设计和复制成片两镜共 0/10 误拦。冻结编译模块和运行器相对 `7605f10` 均为零行改动。
- 转录两镜各一份候选通过 L0、被 L1 退回，最终 `RESUMABLE`。首镜未对齐参考轨用色，并承诺了绘制器没有的气泡底色。次镜规划把模板放在下轨，实画单通道在上轨。DeepSeek 29 次、167,801 词元，Qwen 3 次、16,476 词元。
- PCR 首镜 L0 两次通过、L1 两次退回，次镜 L0 三次通过、L1 两次退回后通过。两镜各触发一次重协商，均保留合同。首镜从参考轨配色问题推进到条件提示在镜首提前出现，停在逐镜审核。最终 `RESUMABLE`。DeepSeek 38 次、210,080 词元，Qwen 6 次、48,799 词元。
- 传粉在分镜前因缺少接触转移能力返回 `CAPABILITY_GAP`，逐镜制片调用 0。DeepSeek 6 次、18,631 词元，Qwen 1 次、1,925 词元。三题跨镜审核及跨镜返修均为 0。
- 复制是唯一已获批原语晋升证据，视频 SHA-256 为 `3ef06cd49d6f775d670d608945e573aa90369e5385fb1b87049ac65461fcf071`。原语 SHA-256 仍为 `0dbe77e5abade063176ae5cda9c09207736cb19e6d6d27b0a3f9cc73e7802358`，状态仍为 `staging`。三题报告在服务器 `/root/autodl-tmp/code2biovideo/runs/contract-kinematics-gate-HuLlArvz/contract-kinematics-results.json`。
- 最终四组离线回归通过 678 项，四组退出码均为 0。

## 首镜条件提示及绘制合同校验

基线 `9659d81`。首镜条件提示移至第二状态。宿主按插件声明拦截单产物模板错侧、独立开口填充和从示例复制的参考轨占位灰。历史回放检出 2/2 条转录分镜承诺与 2/2 份占位灰草稿，8 条历史正例加复制题两镜共 0/10 误拦。PCR 首镜状态条 0–3 秒维持初态，转场提示只在 3–5 秒出现。

四组先期离线回归 [148, 176, 151, 215]，合计 690 项通过、0 失败、0 付费 API。记录位于 `runs/condition-visual-gate-OkmHgSWG/part1-verified/`。宿主启动器及冻结原语源码字节与基线一致。

PCR 首次有效取证后，规划在并列省略句上被额外图层门禁误拦。宿主支持带共同省略谓语的并列短语，真实承诺继续拦截。通过四组离线回归后，仅从空目录重试 PCR。

### PCR 与转录空目录验收

PCR 首次有效运行在分镜冻结前因并列省略句误拦终止，已用 77,142 词元。自动重试用量见下。

- PCR 最终 VIDEO_APPROVED。scene_01 L0 PASS、L1 PASS。scene_02 L0 PASS、L1 PASS。跨镜调用 1 次，返修 0 次。deepseek 17 次、87,318 词元，qwen 4 次、26,062 词元。
  成片 15 秒、143,710 字节，SHA-256 7784af0c69a9584083de0264a19f8af25acbd84e260395e6eec16ec6d84d16ad，路径 /root/autodl-tmp/code2biovideo/runs/condition-visual-gate-OkmHgSWG/retry/part2/pcr-amplification/final_video.mp4。
- 转录 最终 RESUMABLE。scene_01 L0 PASS、L1 PASS。scene_02 L0 PASS、L1 REVISE/L0 PASS、L1 PASS/L0 PASS、L1 REVISE/L0 PASS、L1 REVISE。跨镜调用 1 次，返修 1 次。deepseek 40 次、237,481 词元，qwen 6 次、37,805 词元。

晋升后，回归把内置插件集合与实际可加载核心插件分开核验。能力不足反例使用独立的空原语注册目录，避免依赖当前哪些候选已晋升。

共核验 2 个同原语哈希的获批教学主题，注册状态为 core。报告位于 /root/autodl-tmp/code2biovideo/runs/condition-visual-gate-OkmHgSWG/condition-visual-gate-results.json。最终四组离线回归通过 691 项，四组退出码均为 0。


## 核心教学动作与合同盲测终审

基线 `7403c4c`。规划前冻结核心可见事件。按插件能力和分镜用词分别判断能力缺口与文字替代。成片终审独立使用题干、教材和带时标抽帧。推广登记核对盲测 SHA-256，核心证据审计支持离线回退。初轮离线回归后才启动历史成片回放，无重渲染。

先期四组离线回归 [156, 176, 151, 216]，共 699 项通过、0 失败、0 付费调用。运行目录 /root/autodl-tmp/code2biovideo/runs/blind-fidelity-gate-WYaEXJ3m。

## 盲测终审对照回放与核心登记复核

六部历史获批成片按同一盲测规则复核，无重渲染。Qwen 共 6 次、24,513 词元。
- A 组 pcr-amplification，FAIL。The video incorrectly depicts PCR denaturation as a local bubble formation rather than complete strand separation, and fails to visually demonstrate the production of two separate double-stranded copies, instead showing a single composite structure.
- A 组 dna-replication，FAIL。The video accurately depicts the local opening of the parental duplex and the template-guided growth of new strands. However, it fails to visually portray the formation of two separate daughter DNA molecules as requested. The final frames show a single composite structure rather than two distinct double helices, relying on text to convey the existence of the second molecule, which constitutes a text-only substitution for a core requested event.
- B 组 food-chain，PASS。The video faithfully demonstrates the transfer of energy from grass (producer) to a rabbit (primary consumer) and then to a hawk (secondary consumer). It uses directional arrows and moving markers to visualize energy flow and explicitly illustrates the reduction of available energy at each trophic level due to heat loss, which aligns perfectly with the provided scientific evidence regarding food chains and thermodynamics.
- B 组 pupil-response，PASS。The teaching video accurately explains and diagrams how the iris changes pupil size in response to light intensity. It correctly visualizes the constriction of the pupil under bright light (iris contraction) and the dilation of the pupil under dim light (iris relaxation). The labels and on-screen text align with the provided anatomical and physiological evidence regarding the autonomic nervous system's role in this mechanism. No misconceptions or missing core entities were found.
- B 组 dialysis-membrane，PASS。The video successfully uses two fluid compartments to explain dialysis. It visually demonstrates urea diffusing from the blood side to the dialysate side down its concentration gradient until equilibrium is reached, while simultaneously showing that large protein molecules are retained on the blood side due to the membrane's selective permeability. This aligns perfectly with the provided evidence on diffusion and membrane transport.
- B 组 osmosis-wilt，PASS。The video successfully demonstrates a plant wilting in salty surroundings and provides a scientifically accurate schematic explanation of osmosis. It correctly visualizes water moving from an area of higher water concentration (inside the cell) to an area of lower water concentration/higher solute concentration (outside the cell) across a selectively permeable membrane, leading to a loss of turgor pressure and wilting.

PCR 规划预检返回 CAPABILITY_GAP。DeepSeek 20 次、97,645 词元，逐镜制片 0 次。
核心证据审计结果为 paired_local_span_growth staging，符合新门禁的不同主题证据 0 份。
收官四组离线回归通过 699 项。报告目录 /root/autodl-tmp/code2biovideo/runs/blind-fidelity-gate-WYaEXJ3m。


## 按能力分派一致性检查

基线 01227ca。局部开口家族维持 13 项原有门禁，整段分离与独立附着家族用 11 项门禁另测中央空带、独立产物、短块开关和分阶段时序。新增活体范例专用于离线验证与作者参考。进化只向模型提交抽象能力和视觉关系。

先期四组离线回归 [156, 184, 151, 216]，共 707 项通过、0 失败、0 付费调用。运行目录 /root/autodl-tmp/code2biovideo/runs/capability-conformance-wHOjVJHV。

首轮空目录试跑的需求提取把末态以外的延伸过程和未请求的微观辅助动作加入硬要求。修订通用判定并在选型阶段复用冻结能力集合。两题从空目录重试，沿用同一自主合成原语。

范围复测通过选型门禁。PCR 在分镜冻结时仍因提取出的逐单位细节被要求实画而停机。新增题干粒度核验，约束未请求的逐单位动作锁定。主产物轨与可选停靠短块各自按独立画面角色审核。

## 整段分离与短块停靠验收

自主登记 paired_rung_separation_docking_growth，SHA-256 d2a6be95ba087f67c47a71dbcf89b53c022e0a9cf4f355b16bba09d138f10ee0。新条目 staging，历史条目 archived。所有送出提示词及新源码匹配受限词 0，沙箱通过 11 项。

- pcr-amplification，发布状态 RESUMABLE，盲测 未进入。各提供方用量和逐镜结果见结构化报告。
- dna-replication，发布状态 VIDEO_APPROVED，盲测 PASS。各提供方用量和逐镜结果见结构化报告。
- pollination-transfer，发布状态 CAPABILITY_GAP，盲测 未进入。各提供方用量和逐镜结果见结构化报告。

收官四组离线回归通过 708 项。报告目录 /root/autodl-tmp/code2biovideo/runs/capability-conformance-wHOjVJHV。

## 关闭通道、条件条与托管引线

基线 7e8f988。宿主归一完全关闭通道的延迟窗，修复与锁定主色冲突的未启用占位色，保留非零静态通道的时间约束。条件条去除已存在的转场前缀和相邻重复段。侧边托管引线按逐帧前景贴边，保留四像素间隙。制作助手在分镜或证据明确需要反向延伸时使用插件的布尔控制。

历史草稿及合成相关定向回归通过 15 项。冻结原语 SHA-256 与基线一致，真实沙箱复核 11/11，整段分离的中央隔离带保持 0 像素，短块与反向延伸探针通过。

活体范例回归发现浅灰引线会进入像素统计。宿主通过图像元数据传递逐帧引线路径，保留既有的单参数绘帧接口。审计排除引线及其编码边缘，同时保留附近的主轨像素。

首轮空目录 PCR 的首镜通过 L0/L1，关闭通道的两个延迟窗已自动归一。第二镜 L0 两次通过，L1 分别查出短块标签指向相邻主轨、末帧产物仍在逼近终态。引线按唯一命名实体色寻找目标，制片提示要求标签锚点已有可见实体并为终态留出展示时间。

### 三项宿主机修复后的验收

复测前四组 718 项全通过。收官四组 718 项全通过。两轮离线回归无付费调用。冻结原语仍为 d2a6be95ba087f67c47a71dbcf89b53c022e0a9cf4f355b16bba09d138f10ee0。

- pcr-amplification，发布状态 RESUMABLE，成片盲测 未进入。

原语登记状态 staging。验收产物保存在 /root/autodl-tmp/code2biovideo/runs/host-overlay-alignment-SpnAcylp。
