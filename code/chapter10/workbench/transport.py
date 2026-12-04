"""Loopback desktop access over Docker exec, without adding a sandbox network route."""
import socket
import socketserver
import subprocess
import threading

# Byte-transparent bridge. Runs inside the container, connected only to its loopback.
BRIDGE='''import os,socket,sys,threading
s=socket.create_connection(("127.0.0.1",int(sys.argv[1])),timeout=10)
s.settimeout(None)
def upload():
 try:
  while True:
   chunk=os.read(0,65536)
   if not chunk:break
   s.sendall(chunk)
 except OSError:pass
 finally:
  try:s.shutdown(socket.SHUT_WR)
  except OSError:pass
threading.Thread(target=upload,daemon=True).start()
try:
 while True:
  chunk=s.recv(65536)
  if not chunk:break
  view=memoryview(chunk)
  while view:
   n=os.write(1,view);view=view[n:]
finally:s.close()
'''

class Tunnel:
    def __init__(self,command,name,port):
        self.processes=set();self.lock=threading.Lock();owner=self
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                proc=subprocess.Popen(command+['exec','-i',name,'python3','-u','-c',BRIDGE,str(port)],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
                with owner.lock:owner.processes.add(proc)
                self.request.settimeout(None)
                def upload():
                    try:
                        while True:
                            data=self.request.recv(65536)
                            if not data:break
                            view=memoryview(data)
                            while view:
                                n=proc.stdin.write(view);view=view[n:]
                    except (OSError,ValueError):pass
                    finally:
                        try:proc.stdin.close()
                        except OSError:pass
                threading.Thread(target=upload,daemon=True).start()
                try:
                    while True:
                        data=proc.stdout.read(65536)
                        if not data:break
                        self.request.sendall(data)
                except OSError:pass
                finally:
                    try:self.request.shutdown(socket.SHUT_RDWR)
                    except OSError:pass
                    proc.terminate()
                    try:proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:proc.kill()
                    proc.stdout.close()
                    try:proc.stdin.close()
                    except OSError:pass
                    with owner.lock:owner.processes.discard(proc)
        class Server(socketserver.ThreadingTCPServer):
            daemon_threads=True
            allow_reuse_address=True
        self.server=Server(('127.0.0.1',0),Handler)
        self.url='http://127.0.0.1:'+str(self.server.server_address[1])
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def close(self):
        self.server.shutdown();self.server.server_close()
        with self.lock:
            for proc in list(self.processes):
                try:proc.terminate()
                except OSError:pass
