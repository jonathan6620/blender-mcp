"""Transport regressions: no duplicate edits, clean reconnect, split UTF-8."""
import ast
import json
import socket
import threading
import logging
from dataclasses import dataclass, field
from typing import Dict, Any
from unittest.mock import Mock
from pathlib import Path
import pytest

source = Path(__file__).resolve().parents[1]/'src/blender_mcp/server.py'
node = next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.ClassDef) and n.name=='BlenderConnection')
ns = dict(dataclass=dataclass, field=field, socket=socket, threading=threading,
          Dict=Dict, Any=Any, json=json, logger=logging.getLogger(__name__))
exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns)
Connection = ns['BlenderConnection']

def test_closed_idle_socket_reconnects_before_edit():
    a,b=socket.socketpair();b.close()
    c=Connection('localhost',1,sock=a)
    c._send_command_locked=Mock(return_value={'ok':True})
    assert c.send_command('set_camera') == {'ok':True}
    assert c.sock is None
    assert a.fileno() == -1
    c._send_command_locked.assert_called_once()

def test_read_only_retried_once_after_transport_failure():
    c=Connection('localhost',1)
    c._send_command_locked=Mock(side_effect=[ConnectionError('closed'),{'ok':True}])
    assert c.send_command('get_camera') == {'ok':True}
    assert c._send_command_locked.call_count==2

@pytest.mark.parametrize('command,params',[('set_camera',{}),('execute_code',{}),('start_render',{}),('camera_view',{'action':'restore'})])
def test_edits_never_replayed(command,params):
    c=Connection('localhost',1)
    c._send_command_locked=Mock(side_effect=ConnectionError('closed'))
    with pytest.raises(ConnectionError,match='outcome may be unknown'):
        c.send_command(command,params)
    c._send_command_locked.assert_called_once()

def test_command_error_preserves_connection_and_is_not_retried():
    sock=Mock();c=Connection('localhost',1,sock=sock)
    c.receive_full_response=Mock(return_value=b'{"status":"error","message":"bad input"}')
    with pytest.raises(RuntimeError,match='bad input'):
        c._send_command_locked('set_camera')
    assert c.sock is sock
    sock.close.assert_not_called()

def test_split_unicode_response():
    sock=Mock()
    raw=json.dumps({'status':'success','result':{'name':'β'}},ensure_ascii=False).encode()
    split=raw.index('β'.encode())+1
    sock.recv.side_effect=[raw[:split],raw[split:]]
    c=Connection('localhost',1)
    assert json.loads(c.receive_full_response(sock))['result']['name']=='β'

def test_invalid_envelope_closes_socket():
    sock=Mock();c=Connection('localhost',1,sock=sock)
    c.receive_full_response=Mock(return_value=b'[]')
    with pytest.raises(ConnectionError,match='envelope'):
        c._send_command_locked('get_camera')
    sock.close.assert_called_once();assert c.sock is None

def test_timeout_closes_socket():
    sock=Mock();c=Connection('localhost',1,sock=sock)
    c.receive_full_response=Mock(side_effect=socket.timeout())
    with pytest.raises(ConnectionError):
        c._send_command_locked('get_camera')
    sock.close.assert_called_once();assert c.sock is None
