"""Start an actual desktop and task-local static preview; no host credentials."""
import os
from pathlib import Path
import signal
import subprocess
import time
from activity import record

for part in ('home', 'output', 'input'):
    Path('/workspace', part).mkdir(exist_ok=True)
record('工作空间已启动', '真实 Linux 桌面 /workspace\n左侧为浏览器，右侧为工具执行输出。模型通过工具执行，不模拟鼠标输入。')
settings=Path('/workspace/home/.fluxbox');settings.mkdir(exist_ok=True)
(settings/'init').write_text('session.screen0.toolbar.visible: true\nsession.screen0.toolbar.widthPercent: 100\nsession.screen0.toolbar.height: 28\nsession.screen0.toolbar.tools: workspacename, iconbar, systemtray, clock\nsession.screen0.strftimeFormat: %H:%M\nsession.screen0.workspaces: 1\nsession.screen0.workspaceNames: Agent Workspace\n',encoding='utf8')
(settings/'apps').write_text('[app] (name=xterm)\n [Position] (UPPERLEFT) {780 12}\n [Dimensions] {488 746}\n[end]\n[app] (class=Chromium)\n [Position] (UPPERLEFT) {8 12}\n [Dimensions] {762 746}\n[end]\n',encoding='utf8')
children = []
def start(args):
    children.append(subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

start(['Xvfb', ':1', '-screen', '0', '1280x800x24', '-nolisten', 'tcp'])
for _ in range(100):
    if Path('/tmp/.X11-unix/X1').exists(): break
    time.sleep(.1)
start(['fluxbox'])
start(['x11vnc', '-display', ':1', '-forever', '-shared', '-nopw', '-listen', '127.0.0.1', '-rfbport', '5900'])
start(['websockify', '--web=/usr/share/novnc', '6080', '127.0.0.1:5900'])
start(['python3', '/opt/preview_server.py'])
start(['xterm','-u8','-T','Agent Terminal · 实时工具输出','-fa','Noto Sans Mono CJK SC','-fs','10',
       '-bg','#172c29','-fg','#dbe8d8','-cr','#edc678','-geometry','65x38+780+12',
       '-e','tail','-n','80','-F','/workspace/home/agent-session.log'])
start(['chromium', '--no-sandbox', '--disable-dev-shm-usage', '--no-first-run',
       '--disable-gpu', '--renderer-process-limit=2', '--num-raster-threads=1',
       '--disable-background-networking', '--window-size=762,746', '--window-position=8,12',
       '--user-data-dir=/workspace/home/chromium', 'http://127.0.0.1:8080/index.html' if Path('/workspace/output/index.html').exists() else 'http://127.0.0.1:8080/__desktop'])
def stop(*_):
    for child in children: child.terminate()
    raise SystemExit(0)
signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
while True: time.sleep(1)
