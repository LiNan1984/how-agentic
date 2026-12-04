"""确定性状态实验：定向消息、重复投递与上下文读取，无模型调用。"""
from collections import defaultdict
import json


class Mailbox:
    def __init__(self):
        self.seen = {}
        self.inbox = defaultdict(list)

    def send(self, message_id, sender, recipient, text):
        envelope = {'sender': sender, 'recipient': recipient, 'text': text}
        if message_id in self.seen:
            if self.seen[message_id] != envelope:
                raise ValueError('message_id_collision')
            return False
        self.seen[message_id] = envelope
        self.inbox[recipient].append(envelope)
        return True

    def receive(self, member):
        messages = self.inbox.pop(member, [])
        return messages


def run():
    mailbox = Mailbox()
    history = [{'role': 'user', 'content': '准备把 id 改成 record_id。'}]
    envelope = ('m1', 'caller', 'designer', '调用方仍读取 id，请保留旧字段。')
    assert mailbox.send(*envelope)
    assert not mailbox.send(*envelope)
    assert len(history) == 1  # 发出消息不等于对方已读。
    for message in mailbox.receive('designer'):
        history.append({'role': 'user', 'content': f"{message['sender']}: {message['text']}"})
    assert len(history) == 2 and mailbox.receive('designer') == []
    return history


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
