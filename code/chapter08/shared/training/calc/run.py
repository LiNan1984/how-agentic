"""Launch local-controller Calc-X GRPO on one GPU; default is a printable plan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

CH = Path(__file__).resolve().parent
UP = CH / "upstream/agent-lightning"
sys.path.insert(0, str(CH.parent / "scripts/research"))
from runtime import environment, plan, require_gpu


def commands(profile: str, port: int, run: Path, tracking: str = "disabled",
             data_dir=None, config_file=None, model_path=None):
    model = str(model_path or CH / "models/qwen15")
    smoke = profile in ("smoke", "trajectory")
    train, dev = ("train_smoke", "dev_smoke") if smoke else ("train", "dev")
    dataset = Path(data_dir) if data_dir else CH/'data'
    configuration = Path(config_file) if config_file else CH/f'configs/{profile}.json'
    overrides = json.loads(configuration.read_text())
    if tracking == "offline":
        overrides["trainer.logger"] = ["console", "wandb"]
        overrides["ray_kwargs.ray_init.runtime_env.worker_process_setup_hook"] = "training_observer.setup_worker"
    override_args = [f"{key}={json.dumps(value, separators=(',', ':'))}" for key, value in overrides.items()]
    return [
        [sys.executable, "-m", "agentlightning.server", "host=127.0.0.1", f"port={port}", "key=local-smoke", f"default_proxy.model_name={model}"],
        [sys.executable, "-m", "agentlightning.controller", "runner_type=local", f"agl_server.url=http://127.0.0.1:{port}", "agl_server.key=local-smoke", "local_runner.maximum_size=2"],
        [sys.executable, "train_calc_agent.py", "--train-file", str(dataset / f"{train}.parquet"),
         "--val-file", str(dataset / f"{dev}.parquet"), "--model", model,
         "--agl-base-url", f"http://127.0.0.1:{port}", "--agl-key", "local-smoke", "--run-name", run.name,
         f"trainer.default_local_dir={run / 'checkpoints'}",
         f"agentlightning.hooks={json.dumps(str(CH / 'teaching_hooks.py'))}", *override_args],
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", choices=["trajectory", "smoke", "pilot", "full"], default="smoke")
    p.add_argument('--data-dir', type=Path)
    p.add_argument('--config-file', type=Path)
    p.add_argument('--model-path', type=Path)
    p.add_argument("--port", type=int, default=8181)
    p.add_argument("--run", action="store_true")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--output", type=Path, help="New run directory")
    p.add_argument("--tracking", choices=["disabled", "offline"], default="disabled")
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--validation-temperature', type=float)
    p.add_argument('--worker-hook', default='training_observer.setup_worker')
    a = p.parse_args()
    if not 1 <= a.workers <= 32: p.error('workers must be between 1 and 32')
    run = (a.output or CH / "runs" / f"{a.profile}-{time.time_ns()}").resolve()
    if run.exists():
        p.error("Use a new output directory to preserve earlier evidence")
    if a.profile=='full' and (a.data_dir is None or a.config_file is None):
        p.error('Full runs require an explicit independent data directory and reviewed configuration')
    if a.profile!='full' and any(x is not None for x in (a.data_dir,a.config_file,a.model_path)):
        p.error('Independent data/config/model overrides are restricted to the explicit full profile')
    cmd = commands(a.profile, a.port, run, a.tracking, a.data_dir, a.config_file, a.model_path)
    cmd[1][-1] = f'local_runner.maximum_size={a.workers}'
    if a.validation_temperature is not None:
        cmd[0].extend(['default_proxy.train.temperature=1.0', f'default_proxy.val.temperature={a.validation_temperature}'])
    if a.tracking == 'offline':
        cmd[2] = [f'ray_kwargs.ray_init.runtime_env.worker_process_setup_hook={a.worker_hook}'
                  if x.startswith('ray_kwargs.ray_init.runtime_env.worker_process_setup_hook=') else x for x in cmd[2]]
    cwd = UP / "examples/calc_x"
    if not a.run:
        for command in cmd: plan(command, cwd)
        return
    require_gpu()
    from runtime_compat import apply
    apply()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", a.port))  # fail before spawning if already occupied
    env = environment(CH)
    # setup.sh installs a CUDA 13 toolchain in this environment. Runtime JIT
    # compilation must use it as well, rather than a system CUDA 12 compiler.
    cuda = Path(sys.prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages/nvidia/cu13"
    if (cuda / "bin/nvcc").is_file():
        env["CUDA_HOME"] = str(cuda)
        for key, part in [("PATH", "bin"), ("LIBRARY_PATH", "lib"), ("LD_LIBRARY_PATH", "lib"), ("CPATH", "include")]:
            env[key] = str(cuda / part) + os.pathsep + env.get(key, "")
    env["PYTHONPATH"] = os.pathsep.join([str(CH), str(UP), str(cwd), str(CH.parent / "scripts/research")])
    run.mkdir(parents=True)
    env["WANDB_MODE"] = a.tracking
    if a.tracking == "offline":
        env.setdefault("WANDB_DIR", str(run / "wandb"))
        Path(env["WANDB_DIR"]).mkdir(parents=True, exist_ok=True)
        env["HOW_AGENTIC_METRICS_DIR"] = str(run / "metrics")
    env["RAY_ADDRESS"] = "local"
    # Ray adds a session directory and Unix socket names to this path.
    # Long evidence paths can exceed Linux's 107-byte socket path limit.
    ray_tmp = Path(tempfile.mkdtemp(prefix="ha-ray-", dir="/tmp"))
    env["RAY_TMPDIR"] = str(ray_tmp)
    env["HF_HUB_OFFLINE"] = "1"
    env["HOW_AGENTIC_EVIDENCE_DIR"] = str(run / "rollouts")
    (run / "ray-runtime.json").write_text(json.dumps({"temporary_directory": str(ray_tmp),
        "note": "Short socket path; runtime logs retained in this directory."}, indent=2), encoding="utf8")
    (run / "commands.json").write_text(json.dumps(cmd, ensure_ascii=False, indent=2), encoding="utf8")
    source = run / "source"
    source.mkdir()
    names = ("run.py", "runtime_compat.py", "study_hooks.py", "calc_study_agent.py", "training_observer.py", "teaching_hooks.py", "inspect_rollouts.py", "agent-lightning.source.json", "assets.lock.json")
    if a.profile!='full':names += (f'configs/{a.profile}.json',)
    manifest = {}
    for name in names:
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CH / name, target)
        manifest[name] = hashlib.sha256(target.read_bytes()).hexdigest()
    (run / "source_hashes.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    if a.profile=='full':
        shutil.copyfile(a.config_file,source/'full-configuration.json')
        shutil.copyfile(a.data_dir/'manifest.json',source/'full-data-manifest.json')
    children = []; logs = []
    def interrupted(signum, frame):
        raise KeyboardInterrupt
    previous_sigterm = signal.signal(signal.SIGTERM, interrupted)
    try:
        for i, command in enumerate(cmd):
            if i == 2:
                child = subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf8", errors="replace", bufsize=1)
                children.append(child)
                with (run / "trainer.log").open("w", encoding="utf8") as trainer_log:
                    for line in child.stdout:
                        trainer_log.write(line)
                        trainer_log.flush()
                        print(line, end="", flush=True)
                child.stdout.close()
                if child.wait() != 0: raise RuntimeError("Trainer failed; inspect trainer.log")
                break
            log = (run / ("server.log" if i == 0 else "controller.log")).open("w")
            logs.append(log)
            children.append(subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True))
            if i == 0:
                for _ in range(60):
                    if children[0].poll() is not None: raise RuntimeError("Server exited; inspect server.log")
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{a.port}/healthz", timeout=2) as response:
                            if response.status == 200: break
                    except OSError: pass
                    time.sleep(1)
                else: raise RuntimeError("Server health check timed out")
        (run / "process-completed.json").write_text(json.dumps({"trainer_exit": 0,
             "note": "Inspect gradient metrics, step/checkpoint and reward traces before declaring training verified."}, indent=2))
    finally:
        signal.signal(signal.SIGTERM, previous_sigterm)
        # Stop only process groups started here. Never pkill a user's other training jobs.
        for child in reversed(children):
            try: os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError: pass
        for child in children:
            try: child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
        for log in logs: log.close()


if __name__ == "__main__":
    main()
