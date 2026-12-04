"""One entry point for preparation, diagnosis, and the workbench."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from runtime import Runtime,IMAGE

ROOT=Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser(description='智能体工作台')
    parser.add_argument('command',choices=['build','doctor','serve'])
    parser.add_argument('--wsl',help='使用指定 WSL 发行版中的 Docker，例如 Ubuntu2204')
    args,rest=parser.parse_known_args()
    if args.wsl:os.environ['WORKBENCH_WSL_DISTRO']=args.wsl
    distro=args.wsl or os.environ.get('WORKBENCH_WSL_DISTRO','')
    if args.command=='serve':
        sys.argv=[str(ROOT/'server.py')]+rest
        from server import main as serve
        serve();return
    if rest:parser.error('不支持的参数：'+' '.join(rest))
    runtime=Runtime()
    try:
        if args.command=='doctor':
            status=runtime.health()
            print(json.dumps(status,ensure_ascii=False,indent=2))
            return 0 if status.get('image_ready') else 1
        path=(ROOT/'sandbox').as_posix()
        if distro:
            path=subprocess.check_output(['wsl','-d',distro,'--','wslpath','-a',path],stderr=subprocess.DEVNULL).decode().strip()
        return subprocess.call(runtime.command+['build','-t',IMAGE,path])
    finally:runtime.close()

if __name__=='__main__':sys.exit(main())
