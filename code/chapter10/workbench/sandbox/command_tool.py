"""Execute once; stream the same output to the desktop terminal and tool reply."""
import json
import os
import selectors
import signal
import subprocess
import sys
import time
from activity import record

command=json.load(sys.stdin)['command']
record('$ '+(command if len(command)<=220 else command[:220]+'\n…完整命令见工作台执行过程'))
process=subprocess.Popen(['sh','-lc',command],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                         start_new_session=True)
selector=selectors.DefaultSelector()
selector.register(process.stdout,selectors.EVENT_READ,'stdout')
selector.register(process.stderr,selectors.EVENT_READ,'stderr')
output={'stdout':bytearray(),'stderr':bytearray()};deadline=time.monotonic()+35;timed_out=False
try:
    while selector.get_map():
        if time.monotonic()>deadline:
            timed_out=True
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            break
        for key,_ in selector.select(.15):
            chunk=os.read(key.fileobj.fileno(),4096)
            if not chunk:
                selector.unregister(key.fileobj);continue
            output[key.data].extend(chunk)
            if len(output[key.data])>24000:del output[key.data][:-24000]
            record('stdout' if key.data=='stdout' else 'stderr',chunk.decode('utf8',errors='replace'))
    code=process.wait(timeout=2)
finally:
    selector.close()
    if process.poll() is None:os.killpg(process.pid,signal.SIGKILL);process.wait()
    process.stdout.close();process.stderr.close()
result={'exit_code':124 if timed_out else code,
        'stdout':output['stdout'].decode('utf8',errors='replace')[-16000:],
        'stderr':output['stderr'].decode('utf8',errors='replace')[-8000:]}
record('命令结束',f'exit_code={result["exit_code"]}')
print(json.dumps(result,ensure_ascii=False))
