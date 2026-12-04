# 先安排动作，再生成素材

所需的外置材料与存放位置见[本章材料准备](../../../MATERIALS.md)；已解压统一资源包即可继续。

同一个短片里，建立角色可能只需两秒，倒水需要让观众看清动作，揭晓之后还要留下反应时间。把每个镜头都生成五秒，并不能替代这些判断。

这次修订先由节奏编排成员提出时长，再由独立成员检查因果与交接。协调者结合已有素材确认可执行的版本，随后才发出视频请求。输入要求见[修订任务](REVISION_BRIEF_V2.md)，生成前锁定的交付见[timing-plan-v2.json](timing-plan-v2.json)。

| 镜头 | 剪辑时长 | 要交代的事情 | 素材处理 |
| --- | ---: | --- | --- |
| 认真准备 | 2 秒 | 建立郑重的主厨状态 | 复用开场 |
| 倒热水 | 5 秒 | 清楚看到倒水与停止，食物留在画外 | 新生成 5 秒 |
| 等待揭晓 | 3 秒 | 盖好的餐罩引起期待 | 复用关闭姿态，前段正放后倒放 |
| 泡面揭晓 | 7 秒 | 看清普通纸杯泡面，再观察得意反应 | 新生成 7 秒 |

倒水之后切到已经盖好的餐罩，省略放壶、盖罩与摆盘。这里使用时间省略的剪辑，不要求模型在一个镜头里完成所有操作。最后两段则要保持同一机位、盘子位置和握持姿态，实际生成后需要检查切点。

## 一份计划贯穿制作

- `target_seconds` 决定镜头在成片中占多久。
- `generation_seconds` 决定提交给视频服务的生成时长；复用的镜头填写 `null`。
- `start_state`、`end_state` 与 `action_timing` 说明动作怎样开始、结束，什么时候应该看到关键变化。
- `source_path`、`source_in_seconds` 与 `editorial_mode` 指定采用哪份素材、从哪里剪入。
- `beats` 把声音挂在镜头内的时间点上，整片长度变化时不再沿用旧版的固定秒数。

模型生成时长的范围取决于具体服务。本例所用线路的文档给出4—15秒，因此两秒的开场可以从较长素材中剪出，而七秒的揭晓需要足够长的真实素材。程序不会把不足部分默默冻结补齐。[服务参数说明](https://kuaipao.apifox.cn/521245156e0)

## 先复现剪辑

以下命令在 `film_studio` 目录执行。先按上级README创建虚拟环境并安装依赖；已有素材，无需配置密钥。使用新的输出文件名，旧结果不会被覆盖。

```powershell
.venv/Scripts/python gudang_timeline.py --plan examples/gudang/timing-plan-sound-v3.json --output D:/FilmWork/gudang-edit.mp4 --evidence D:/FilmWork/gudang-edit.json
.venv/Scripts/python gudang_score_timeline.py --plan examples/gudang/timing-plan-sound-v3.json --video D:/FilmWork/gudang-edit.mp4 --output D:/FilmWork/gudang-score.mp4
```

后期计划 `timing-plan-sound-v3.json` 保持原分镜与时长，只调整声音。它补上本地合成水声和轻微金属声；模型原音轨不混入新版本，生成前冻结的 `timing-plan-v2.json` 保持不变。

## 调整一次等待与声音

第 6.7 节建议从一次局部改动开始：缩短等待，但保留揭晓后的反应时间。可以自行决定节奏；下面以等待段从 3 秒改为 2 秒说明需要一起检查的内容。

复制后期计划，保留原版：

```powershell
Copy-Item examples/gudang/timing-plan-sound-v3.json examples/gudang/my-edit.json
```

把修改目标交给编码智能体时，让它先读取计划与 `gudang_timeline.py`、`gudang_score_timeline.py`，说明影响范围，再编辑副本。对应关系如下：

| 位置 | 这次要检查什么 |
| --- | --- |
| 第三镜 `target_seconds` | 改为 2 秒，同步说明字段 `seconds` |
| 第三镜 `source_window_seconds` | 当前采用正放再倒放，窗口应为目标时长的一半，即 1 秒 |
| 第三镜的 `beats` | 原上行音从镜头内 1.9 秒开始，会越界；可提前到 1.3 秒，或另选声音安排 |
| 第四镜的声音 | 保持镜头内偏移时，会随第四镜整体提前，不必逐条减一秒 |
| 计划说明 | 同步总长 16 秒、384 帧、第四镜起点 9 秒，以及动作说明与 `sound_policy` 中的全片时间 |

`target_seconds` 和 `beats` 是运行依据；总长及全片时间说明不会替你更新。新计划应改名并注明它是后期修订，不沿用原来的“生成前锁定”状态或审阅结论。此次仅做本地剪辑，不执行视频提交命令。

```powershell
.venv/Scripts/python gudang_timeline.py --plan examples/gudang/my-edit.json --output D:/FilmWork/my-edit.mp4 --evidence D:/FilmWork/my-edit.json
.venv/Scripts/python gudang_score_timeline.py --plan examples/gudang/my-edit.json --video D:/FilmWork/my-edit.mp4 --output D:/FilmWork/my-story.mp4
```

播放新旧两版，检查等待与揭晓的接点、动作完整性、声音位置和停顿。程序通过说明素材范围、时长等条件满足要求，节奏是否更合适仍由观看决定。再次调整时使用新的输出名。

## 再制作自己的镜头

需要生成新素材时，按[接口配置](../../API_SETUP.md)设置文字与视频环境变量。复制计划后，为新素材选择不同文件名：

```powershell
Copy-Item examples/gudang/timing-plan-v2.json examples/gudang/my-plan.json
```

打开 `my-plan.json`，将第二镜的 `source_path` 改为 `my-pour.mp4`，第四镜改为 `my-reveal.mp4`，再修改动作、时长或参考图。第一、第三镜保持原文件名即可复用。自己生成的素材和参考图放在计划所在目录；原始配套素材由程序从统一资源目录读取。

```powershell
# 检查请求范围，不调用服务。
.venv/Scripts/python gudang_produce_plan.py dry-run --plan examples/gudang/my-plan.json --workdir D:/FilmWork/my-gudang

# 只有决定生成新素材时执行这一条。
.venv/Scripts/python gudang_produce_plan.py submit --plan examples/gudang/my-plan.json --workdir D:/FilmWork/my-gudang

# 查询原任务；完成时下载，不重新创建视频。
.venv/Scripts/python gudang_produce_plan.py poll --plan examples/gudang/my-plan.json --workdir D:/FilmWork/my-gudang
```

生成完成后，将本地剪辑命令的计划改为 `my-plan.json`。提交期间保持计划和参考图不变；进一步修改时新建制作目录和素材版本。已有输出会被保护，不会因误运行默认命令再次收费覆盖。

若希望模型协助规划自己的节奏，可复制[修订要求](REVISION_BRIEF_V2.md)并修改故事约束，再用 `gudang_refine.py --brief 新要求路径 --workspace 新工作目录` 生成方案和独立审阅。它不会自动进入视频制作：先把可用方案整理为时间线计划，核对动作与交接，再决定生成范围。

展示页可看片和定位各段；参考图导入、局部替换与时间线制作使用上述命令行，尚未接入原网页的整片制作按钮。图像由内置工具制作，视频由外部API生成，协调者参与视觉检查与剪辑判断。
