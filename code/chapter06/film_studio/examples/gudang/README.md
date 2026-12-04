# 咕铛的厨房

一只过分郑重的小鸟，认真倒水、隆重揭罩，最后端出一杯普通泡面。这个短片围绕动作交代、镜头交接和喜剧停顿展开。

## 先看作品

[播放 17 秒短片](gudang-story-v4.mp4) · [查看逐秒画面](story-contact-v3.jpg)

| 段落 | 时长 | 画面要交代什么 |
| --- | ---: | --- |
| 认真准备 | 2秒 | 建立一本正经的主厨形象 |
| 倒热水 | 5秒 | 真正倒出热水并停流，食物留在画外 |
| 等待揭晓 | 3秒 | 盖好的餐罩制造期待 |
| 泡面揭晓 | 7秒 | 看清普通纸杯泡面，再留出反应时间 |

时长在生成前写入[分镜计划](timing-plan-v2.json)，生成请求、剪辑和声音都读取这份安排。第一、第三段复用已有素材，只重新生成倒水和揭晓两段。没有将所有镜头先做成五秒，再靠静止画面补足时长。

## 从问题走到修改

只拍冒蒸汽的水壶，观众可能看不出它与泡面的联系。对照[水壶画面](s02-contact-v1.jpg)与[倒水画面](s02-pour-contact-v2.jpg)，检查关键动作是否真正发生。成片保留实际倒水，放壶、盖罩和摆盘则由剪辑省略。

旧版的杯壁像面条，新版加入揭晓后的纸杯参考，明确杯壁为光滑奶白、面条只在杯口内。第三段则复用前1.5秒并反放，形成三秒的关闭姿态停顿，接上下一段揭罩。[接点两帧](story-reveal-boundary-v3.jpg)用于检查盘子、餐罩与握持位置有没有突然改变。

声音由本地合成，包括短鼓点、上行音、倒水拟音、轻微揭罩金属声、电子拍击和结尾双音。揭晓时留出空白，没有使用模型原音轨或真人笑声。调整声音时，先按时间线指南输出自己的版本，再和附带成片比较揭晓前后的停顿。

## 成员怎样交接

| 环节 | 交付 | 下一步检查 |
| --- | --- | --- |
| 节奏与动作编排 | 每镜时长、动作、起止状态 | 因果是否清楚，关键动作是否有时间完成 |
| 独立审阅 | 具体问题与修订建议 | 能否用已有素材解决，哪些镜头确实需要重做 |
| 协调与素材制作 | 锁定分镜、参考图、视频 | 画面是否执行了文字要求 |
| 剪辑与声音 | 按计划形成的时间线 | 接点是否跳动，揭晓与声音是否对齐 |

文字成员有独立上下文，审阅意见与协调裁定均保留；图像生成、视频生成和FFmpeg是它们使用的工具。本次协调者还参与了视觉检查与剪辑判断，不能把它称为完全自动的成片系统。

## 运行与改造

按[时间线指南](TIMELINE.md)运行。项目已经附带真实素材，只运行本地剪辑和声音命令即可重新组合，不需要再次支付视频生成费用。准备制作新镜头时，先改动作、时长与参考，再为新版本设置不同的制作目录和素材文件名。

- `gudang_refine.py`：使用文字API提出节奏方案并独立复核，保留交付记录。
- `gudang_produce_plan.py`：读取锁定分镜，只生成需要替换的镜头；先用 `dry-run` 检查请求范围。
- `gudang_timeline.py`：按每镜时长、入点和显式剪辑方式合成；素材不足时停止。
- `gudang_score_timeline.py`：按镜头内的节拍位置生成独立电子音轨。

图片采用Codex内置工具制作并以文件交接，视频使用外部API。内置图像工具不等于本地Python可自动调用的公开API。这条案例命令行流程尚未接入原网页的整片制作按钮；网页的服务配置另见上级 `API_SETUP.md`。

## 创作与复查材料

- [本地展示页](http://127.0.0.1:18766/showcase)（需先启动工作台）。
- [创作设定](CREATIVE_BRIEF.md)、[镜头修订要求](REVISION_BRIEF_V2.md)、[协调裁定](timing-adjudication-v2.json)。
- [角色概念](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/resolve/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/film_studio/examples/gudang/character-concept-v1.png)、[倒水参考图](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/resolve/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/film_studio/examples/gudang/s02-pour-keyframe-v2.png)、[揭罩前](reveal-before-v1.png)、[揭罩后](https://huggingface.co/datasets/jjyaoao/how-agentic-resources/resolve/b753bdced8fa886a51aded38bd24303e232b9192/resources/chapter06/film_studio/examples/gudang/reveal-after-v1.png)。这些图片是设计图，不是视频截帧。
- 图像提示词：[角色](IMAGE_PROMPT.txt)、[揭罩关键画面](KEYFRAME_PROMPTS.md)、[第一版准备与水壶](PRODUCTION_PROMPTS_V1.md)、[倒水修订](POUR_IMAGE_PROMPT_V2.md)。
- [倒水抽帧](s02-pour-contact-v2.jpg)、[纸杯揭晓抽帧](s04-cup-contact-v2.jpg)、[本版画面审阅](visual-review-v3.json)。
- [预算与用量口径](BUDGET.md)。任务记录保留实际模型和失败情况，费用以账户账单为准。

模型API凭据只从本机环境变量读取，不写进教材和分享文件；临时下载签名也不进入这里的交付记录。
