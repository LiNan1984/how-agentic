"""A readable mirror of real sandbox activity. Never simulates GUI input."""
import fcntl
from pathlib import Path
import re
import time

LOG = Path('/workspace/home/agent-session.log')

def record(label, content=''):
    text = f'\n[{time.strftime("%H:%M:%S")}] {label}\n{str(content)[:24000]}\n'
    text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text)
    text = ''.join(c for c in text if c in '\n\t' or ord(c) >= 32)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('a+', encoding='utf8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        if f.tell() > 512000:
            f.seek(0); tail=f.read()[-64000:];f.seek(0);f.truncate();f.write(tail)
        f.write(text)

if __name__ == '__main__':
    import json, sys
    data=json.load(sys.stdin);record(data['label'],data.get('content',''))
