"""Check the full browser DOM before shortening the diagnostic excerpt."""
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import urllib.request

result={'passed':False,'scope':'文件存在、HTTP 页面可被 Chromium 载入；内容质量与交互仍需查看'}
try:
    page=Path('/workspace/output/index.html')
    if not page.is_file() or page.stat().st_size<=100:raise ValueError('缺少完整的 output/index.html')
    with urllib.request.urlopen('http://127.0.0.1:8080/index.html',timeout=5) as response:
        if response.status!=200:raise ValueError('网页未能通过 HTTP 读取')
    with tempfile.TemporaryDirectory(prefix='page-check-') as profile:
        process=subprocess.Popen(['chromium','--headless','--no-sandbox','--disable-dev-shm-usage',
            '--disable-gpu','--renderer-process-limit=2','--num-raster-threads=1',
            '--user-data-dir='+profile,'--dump-dom','http://127.0.0.1:8080/index.html'],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        try:output,errors=process.communicate(timeout=28)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL);process.communicate();raise ValueError('浏览器载入超时')
        dom=output.decode('utf8',errors='replace')
        result.update(passed=process.returncode==0 and '<body' in dom.lower() and 'id="main-frame-error"' not in dom,
                      exit_code=process.returncode,dom_bytes=len(output),dom_excerpt=dom[:1500])
        if not result['passed']:result['error']=errors.decode('utf8',errors='replace')[-1200:]
except Exception as error:result['error']=str(error)
print(json.dumps(result,ensure_ascii=False))
