"""Task-local preview plus a launch page; no access to the controller origin."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory='/workspace/output',**kwargs)
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/__desktop':
            data=Path('/opt/welcome.html').read_bytes()
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        else:super().do_GET()

ThreadingHTTPServer(('127.0.0.1',8080),Handler).serve_forever()
