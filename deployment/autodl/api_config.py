"""Configure model APIs once and pass them to a chapter's launch command."""
import argparse
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import warnings
from urllib.parse import urlsplit

DEFAULT = Path.home() / '.config' / 'how-agentic' / 'api.json'
SERVICES = {'TAVILY_API_KEY': 'Tavily 搜索 Key', 'AMAP_API_KEY': '高德 Web 服务 Key',
            'ARK_API_KEY': '火山方舟媒体 Key', 'FAL_KEY': 'fal 媒体 Key'}


def read_config(path):
    if not path.exists():
        return {'version': 1, 'model': {}, 'services': {}}
    value = json.loads(path.read_text(encoding='utf-8'))
    if value.get('version') != 1 or not isinstance(value.get('model'), dict) or not isinstance(value.get('services'), dict):
        raise ValueError('配置格式不正确，请检查配置文件。')
    return value


def validate_model(model):
    if not all(isinstance(model.get(k), str) and model[k].strip() for k in ('base_url', 'model_id', 'api_key')):
        raise ValueError('请先运行 configure，填写接口地址、模型 ID 和密钥。')
    url = urlsplit(model['base_url'])
    if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('接口地址应为不含密钥、查询参数的 HTTP(S) 基础地址。')
    if url.path.rstrip('/').endswith('/chat/completions'):
        raise ValueError('填写接口基础地址即可，不要包含 /chat/completions。')


def prompt(label, previous='', secret=False):
    suffix = '（已配置；回车保留，输入 - 清除）' if previous else '（可跳过）'
    if secret:
        # Do not fall back to displaying secrets when no terminal is available.
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            value = getpass.getpass(label + suffix + '：').strip()
    else:
        suffix = f'（{previous}；回车保留）' if previous else ''
        value = input(label + suffix + '：').strip()
    return '' if value == '-' else value or previous


def write_config(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.api-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        if os.name != 'nt':
            os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def configure(path, services=False):
    if not sys.stdin.isatty():
        raise ValueError('请在交互终端中配置，密钥不会从命令行参数读取。')
    data = read_config(path)
    print('填写服务商提供的基础地址与准确模型 ID。密钥输入不显示；可按 Ctrl+C 取消。')
    model = data['model']
    for key, label in [('base_url', '模型接口地址'), ('model_id', '模型 ID'), ('api_key', '模型 API Key')]:
        model[key] = prompt(label, model.get(key, ''), secret=key == 'api_key')
    if not any(model.values()):
        print('已跳过模型配置。')
        return
    validate_model(model)
    if services:
        print('以下服务仅在相应实验中使用，可以留空。')
        for key, label in SERVICES.items():
            data['services'][key] = prompt(label, data['services'].get(key, ''), secret=True)
    write_config(path, data)
    print(f'配置已保存到 {path}。未发出 API 请求。')


def child_environment(data):
    model = data['model']
    validate_model(model)
    env = os.environ.copy()
    mappings = {'base_url': ('BOOK_BASE_URL', 'LLM_BASE_URL'),
                'model_id': ('BOOK_MODEL', 'LLM_MODEL_ID', 'LLM_MODEL'),
                'api_key': ('BOOK_API_KEY', 'LLM_API_KEY', 'FILM_LLM_KEY')}
    for source, names in mappings.items():
        for name in names:
            env[name] = model[source]
    for name in SERVICES:
        value = data['services'].get(name)
        if value:
            if not isinstance(value, str):
                raise ValueError('服务密钥必须为文本。')
            env[name] = value
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=DEFAULT, help='Personal configuration outside the tutorial directory')
    sub = parser.add_subparsers(dest='action', required=True)
    setup = sub.add_parser('configure', help='填写或更新个人 API 配置')
    setup.add_argument('--services', action='store_true', help='同时填写搜索、地图与媒体服务 Key')
    run = sub.add_parser('run', help='使用个人配置启动一个实验；不会安装依赖')
    run.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.action == 'configure':
            configure(args.config, args.services)
            return 0
        command = args.command[1:] if args.command[:1] == ['--'] else args.command
        if not command:
            raise ValueError('请在 run -- 后填写章节指南中的启动命令。')
        return subprocess.call(command, env=child_environment(read_config(args.config)))
    except (ValueError, OSError, getpass.GetPassWarning) as error:
        # Error messages never include the saved configuration or command arguments.
        print(str(error) if isinstance(error, ValueError) else '无法完成操作，请检查文件权限、终端和启动程序。', file=sys.stderr)
        return 2
    except (EOFError, KeyboardInterrupt):
        print('\n已取消配置或运行。', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
