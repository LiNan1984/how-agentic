"""Read-only checks for a prospective book image; never starts an experiment."""
import argparse
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

def command(name,args):
    executable=shutil.which(name)
    if not executable: return {'installed':False}
    try:
        r=subprocess.run([executable,*args],capture_output=True,text=True,timeout=15)
        return {'installed':True,'exit_code':r.returncode,'output':(r.stdout+r.stderr).strip()[:1500]}
    except subprocess.TimeoutExpired: return {'installed':True,'timeout':True}
    except OSError as error: return {'installed':True,'runnable':False,'error':str(error)}

def inspect():
    data=Path('/root/autodl-tmp')
    root=Path('/') if platform.system()=='Linux' else Path.cwd().anchor
    report={'python':platform.python_version(),'platform':platform.platform(),
            'disk':{'system':shutil.disk_usage(root)._asdict()},
            'tools':{'ffmpeg':command('ffmpeg',['-version']),
                     'docker':command('docker',['info','--format','{{.ServerVersion}}']),
                     'gpu':command('nvidia-smi',['--query-gpu=name,memory.total,driver_version','--format=csv,noheader']),
                     'vulkan':command('vulkaninfo',['--summary'])},
            'all_chapters_verified':False}
    if data.exists(): report['disk']['data']=shutil.disk_usage(data)._asdict()
    cgroup=Path('/sys/fs/cgroup/memory.max')
    if cgroup.exists(): report['cgroup_memory_limit']=cgroup.read_text().strip()
    status=Path('/proc/self/status')
    if status.exists():
        fields=dict(line.split(':',1) for line in status.read_text().splitlines() if ':' in line)
        capabilities=int(fields.get('CapEff','0').strip(),16)
        report['container_permissions']={'cap_sys_admin':bool(capabilities & (1<<21)),
                                         'cap_net_admin':bool(capabilities & (1<<12)),
                                         'seccomp_mode':fields.get('Seccomp','unknown').strip(),
                                         'docker_socket':Path('/var/run/docker.sock').exists()}
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path); a=p.parse_args()
    result=inspect(); text=json.dumps(result,ensure_ascii=False,indent=2)
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(text,encoding='utf-8')
    print(text)
