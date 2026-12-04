# 任务、消息与版本

以下三个短程序对应第 6.5 节的运行机制，用于观察协作过程中的状态迁移。关于委派、交接与协商的完整实践，请使用实验 6-1、6-2 和 6-3。

在 `code/chapter06/` 目录下执行以下命令，无需接入模型服务：

```powershell
python run.py --basic board
python run.py --basic mailbox
python run.py --basic review
```

## 4. 共享任务板

对应正文第 6.4.2 节。

[04_task_board.py](04_task_board.py) 仅包含写作和审阅两个任务。程序先尝试领取尚未就绪的审阅任务，再让两名工作者竞争写作任务。领取操作的核心逻辑如下：

```python
with self.lock:
    task = self.tasks[name]
    if task['state'] != 'pending':
        return False
    if any(self.tasks[d]['state'] != 'accepted' for d in task['deps']):
        return False
    task.update(state='running', owner=member)
    return True
```

运行 `--basic board` 后，两次竞争中恰好一次成功，且只有在写作任务被验收后，审阅任务才允许领取。这里的 `accept` 假设外部已完成验收，仅用于演示状态迁移，不执行内容质量检查。此外，锁仅在单进程内生效，跨进程持久化与恢复将在第 10 章继续展开。

修改练习：尝试由另一位成员接收写作结果，或在写作完成前直接领取审阅任务。应用到片场场景时，整份分镜齐备后才能进入统一审阅。

## 5. 定向消息

对应正文第 6.5.4 节。

[05_mailbox.py](05_mailbox.py) 演示调用方通知设计成员“保留旧字段”。发送、接收和写入会话属于三个独立动作：

```python
mailbox.send('m1', 'caller', 'designer', '调用方仍读取 id，请保留旧字段。')
for message in mailbox.receive('designer'):
    history.append({'role': 'user', 'content': f"{message['sender']}: {message['text']}"})
```

运行 `--basic mailbox` 后，同一编号的消息重复发送只会进入邮箱一次，且只有经过接收后才会写入成员历史。这一单进程示例未实现锁、持久化与消费确认，进程在取出消息后若发生崩溃会导致未处理消息丢失。实际应用中的可靠交付还须补齐这些机制。

修改练习：保持消息 ID 不变、修改正文后再次发送，确认系统拒绝冲突。或者跳过 `receive` 调用，观察会话为何未能获取对方信息。定向消息是团队协商的基础，片场主项目当前采用固定分工与统一审阅，未启用自由聊天。

## 6. 审阅与局部返工

对应正文第 6.5.2 节。

[06_review.py](06_review.py) 使用两页短文案，检查每页字数是否超过十二字。审阅返回页面版本号与问题页号，合并前同时校验版本和修改范围：

```python
if report['version'] != version(pages):
    raise ValueError('stale_review')
if set(replacements) != set(report['issues']):
    raise ValueError('repair_only_reported_pages')
```

运行 `--basic review` 后，只有第二页内容发生变化，复审对应的版本号也不同于首次审阅。此处的审阅属于确定性的长度检查，实验 6-1 则进一步使用模型审阅实际分镜。

修改练习：在审阅结束后改动原页面，再尝试合并，观察过期报告为何被拒绝。或者让编辑一并修改第一页，观察范围校验如何拦截越界改动。片场中的审阅意见同样必须绑定当前分镜版本。

## 回到片场

[实验 6-1](../../6-1_storyboard_collaboration/README.md) 将分工与审阅应用于同一个故事，[实验 6-6](../../6-6_film_extension/README.md) 则引导你在片场中新增自己的协作功能。以上短程序仅作为机制参考，不必将每一项都直接装入主项目。
