# BioVideoAgent V6.0 第一阶段

使用证据冻结、多分镜规划、无字画面生成、程序化绘图、确定性字幕和分段审核，制作 15 至 40 秒的生物教学视频。命令行在此时长范围内默认使用 V6，`--engine v5.1` 可使用原流程。网页沿用同一命令行入口。真实运行使用项目现有的 Linux、Manim 沙箱、FFmpeg 和模型配置。

```bash
python generate_biology_video.py --engine v6 \
  --request "Explain how the shape of a human red blood cell helps it transport oxygen." \
  --duration 18 --require-mixed --output outputs/example
```

`--dry-run` 只验证命令参数。`--resume` 使用相同的任务参数和输出目录继续已有任务，保留已冻结的事实、已保存的分镜和已记账的请求。已通过审核的成片依据文件哈希复用。单次任务的 DeepSeek、Wan 文生图、Wan 图生视频和千问额度分别为 30、5、3、8 次。单分镜千问最多两次。生成式分镜通常将这两次分别用于首帧与宫格审核。二次视觉复核需要剩余额度。额度不足的分镜留在待审核状态。

运行 D01 的已声明任务，沿用既有的环境变量文件和验证过的 Wan 业务空间配置。

```bash
python experiments/biovideo_v6_phase1/run_d01.py outputs/v6_phase1/D01 \
  --wan-config <已有 Wan 工作空间配置文件>
```

导出小型交付包时，`--tests` 指向本轮服务器上的回归汇总日志。视频保留在原任务目录。图生视频阶段使用已通过核验的 PNG 作为首帧输入。公开的模型接口规范见[文生图](https://help.aliyun.com/en/model-studio/text-to-image-v2-api-reference)和[图生视频](https://help.aliyun.com/en/model-studio/wan3-video-generation-api-reference)。

