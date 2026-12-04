"""Bounded, direct HTTP transport for the text-only chapter experiments."""
import http.client
import json
import math
import os
from pathlib import Path
import socket
import sys
import threading
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from chat_response import ResponseError, TextResponse


def settings():
    result = {}
    for name, default in [('connect', 15), ('read', 120), ('total', 300)]:
        value = float(os.getenv('LLM_'+name.upper()+'_TIMEOUT', default))
        if not math.isfinite(value) or not 0 < value <= 1800:
            raise ValueError('请求超时必须是 0 到 1800 秒之间的有限正数。')
        result[name] = value
    stream = os.getenv('LLM_STREAM', '1')
    if stream not in ('0', '1'):
        raise ValueError('LLM_STREAM 只能为 0 或 1。')
    result['stream'] = stream == '1'
    return result


def complete(endpoint, key, payload, options, record):
    url = urlsplit(endpoint)
    connection_type = http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection
    connection = connection_type(url.hostname, url.port, timeout=min(options['connect'], options['total']))
    expired = threading.Event()
    sockets = []
    decoder = None
    start = time.monotonic()

    def expire():
        expired.set()
        for active_socket in sockets:
            try:
                active_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    timer = threading.Timer(options['total'], expire)
    timer.daemon = True
    timer.start()
    try:
        record['phase'] = 'connecting'
        connection.connect()
        active_socket = connection.sock
        sockets.append(active_socket)
        if expired.is_set():
            raise ResponseError('total_timeout', '请求超过总时限。')
        active_socket.settimeout(min(options['read'], options['total'] - (time.monotonic()-start)))
        record['phase'] = 'sending_request'
        connection.request('POST', url.path or '/', body=json.dumps(payload).encode('utf8'),
                           headers={'Content-Type':'application/json', 'Authorization':'Bearer '+key})
        record['phase'] = 'waiting_headers'
        response = connection.getresponse()
        record.update(http_status=response.status, content_type=response.getheader('Content-Type', ''),
                      headers_seconds=round(time.monotonic()-start, 3))
        if response.status != 200:
            raise ResponseError('http_error', '服务返回 HTTP '+str(response.status)+'。')
        record['phase'] = 'reading_body'
        decoder = TextResponse(record['content_type'])
        record['protocol'] = decoder.protocol
        while not decoder.done:
            if expired.is_set():
                raise ResponseError('total_timeout', '请求超过总时限。')
            chunk = response.read1(8192)
            if not chunk:
                break
            if 'first_body_seconds' not in record:
                record['first_body_seconds'] = round(time.monotonic()-start, 3)
            decoder.feed(chunk)
        if expired.is_set():
            raise ResponseError('total_timeout', '请求超过总时限。')
        record['phase'] = 'validating_response'
        return decoder.finish()
    except Exception as error:
        if expired.is_set():
            raise ResponseError('total_timeout', '请求超过总时限。') from None
        if isinstance(error, http.client.IncompleteRead):
            raise ResponseError('incomplete_response', '响应连接在正文接收完成前中断。') from None
        if isinstance(error, (TimeoutError, socket.timeout)):
            code = 'connect_timeout' if record['phase'] == 'connecting' else 'read_timeout'
            raise ResponseError(code, '连接或读取等待超过配置时限。') from None
        raise
    finally:
        timer.cancel()
        connection.close()
        if decoder is not None:
            record.update(response=decoder.public(), usage=decoder.usage or None,
                          response_bytes=decoder.bytes, stream_events=decoder.events, stream_done=decoder.done)
