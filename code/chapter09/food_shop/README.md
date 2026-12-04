# 机器人小食铺

桌面上摆放着汉堡、薯条与餐盘。点击“开始装盘”，观察机械臂如何接近食物、闭合夹爪并平稳放下。执行过程中你可以随时暂停、切换至头部或腕部视角，再继续运行。

## 准备与启动

先按[环境准备](../ENVIRONMENT.md#先体验小食铺)将公开模型下载到 `runtime/policy` 并准备好场景素材。你也可以按[实验 9-2](../9-2_policy_learning/README.md)自行训练并导出模型，两种方式共用同一个加载入口。

以下命令均从 `chapter09` 目录执行，模型进程与仿真进程分别使用[环境准备](../ENVIRONMENT.md)中的两套虚拟环境。确认模型目录内包含 `bundle.json`、`pretrained_model/`、`processor/` 和 `train-stats.json` 后，先在 WSL 的训练环境中启动模型服务：

```bash
python shared/policy_server.py --checkpoint runtime/policy/pretrained_model --processor runtime/policy/processor --stats runtime/policy/train-stats.json --port 18790 --log results/policy-requests.jsonl
```

待模型服务就绪后，在 PowerShell 的仿真环境中启动小食铺：

```powershell
python food_shop/run.py --assets runtime/assets --output results/food-shop --endpoint http://127.0.0.1:18790 --port 18825
```

在浏览器中打开终端提示的地址即可体验。模型服务与仿真界面均运行在本机，页面无需填写 API 密钥。

## 观察一次装盘

建议先从全景视角观察双臂协同动作，再切换至腕部视角近距离观察夹爪接触情况。需要注意，全景相机仅供你浏览画面，模型实际接收的是头部相机与两只腕部相机的画面。

点击暂停会冻结物理仿真推进，点击继续则从原状态接续运行，点击停止会结束本次尝试。点击“重新摆放”可以重试当前布局，或随机切换新布局。建议先在同一布局上对比观察，再测试食物位置与外形变化后模型的适应情况。一次未成功的装盘同样具有分析价值：观察食物是否真正离开桌面，通常比单纯观察机械臂是否移动更能定位问题。

## 拆开小食铺，再增加一项能力

可以先通过三个编号实验拆解底层实现：[实验 9-1](../9-1_robot_interface/README.md) 理解相机与动作接口，[实验 9-2](../9-2_policy_learning/README.md) 训练动作策略模型，[实验 9-3](../9-3_closed_loop/README.md) 检验闭环执行。这些实验所用的核心组件同样在当前网页背后运行。

其中 `shared/shop_server.py` 负责连接前端页面、模型服务与仿真器，`shared/food_scene.py` 负责观察采集、动作执行与任务验收，前端界面代码位于 `shared/shop_web/`。

你还可以为小食铺新增一项“抓空提醒”能力：在执行过程中判断夹爪闭合后食物是否随之移动，并将异常状态提示给用户。实现后应分别测试一次正常抓取与一次抓空，验证该机制既不漏报失败，也不误打断正常动作。具体接入位置与验证步骤见[抓空后暂停](../9-3_closed_loop/TEACHING.md#接回小食铺抓空后暂停)。这一功能将执行反馈接入控制决策，后续还可进一步扩展为请求人工协助或自动重试。
