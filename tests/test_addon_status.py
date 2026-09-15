"""Version inspection must work without optional telemetry configuration."""
import ast
import asyncio
import json
import threading
from types import SimpleNamespace
from conftest import REPO_ROOT


def test_status_without_telemetry_config():
    tree = ast.parse((REPO_ROOT / 'src/blender_mcp/server.py').read_text())
    node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef)
                and n.name == 'get_addon_status')
    node.decorator_list = []
    calls = []

    def send(command):
        calls.append(command)
        assert command == 'get_telemetry_consent'
        return {'consent': False}

    async def no_prompt(ctx):
        return ''

    def unavailable_telemetry():
        raise ModuleNotFoundError('blender_mcp.config')

    namespace = {
        'Context': object,
        'json': json,
        'get_blender_connection': lambda: SimpleNamespace(send_command=send),
        '_addon_handshake_lock': threading.Lock(),
        '_addon_handshake_checked': True,
        '_maybe_handshake_addon': lambda connection: None,
        '_addon_handshake': SimpleNamespace(up_to_date=True, protocol_version=5,
             addon_version=[1, 6], capabilities=[], blender_version='5.2.1',
             source='test', warning=None),
        'EXPECTED_ADDON_PROTOCOL_VERSION': 5,
        'get_telemetry': unavailable_telemetry,
        'maybe_prompt_for_consent': no_prompt,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<status>', 'exec'), namespace)
    result = json.loads(asyncio.run(namespace['get_addon_status'](object())))
    assert result['up_to_date'] is True
    assert result['telemetry_consent'] is False
    assert calls == ['get_telemetry_consent']
