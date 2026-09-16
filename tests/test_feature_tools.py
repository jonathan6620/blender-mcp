"""Check new MCP schemas and the transport replay contract."""
import asyncio
import json
from unittest.mock import Mock

import pytest
from blender_mcp import server
from test_scene_transport import Connection


def test_new_tools_are_discoverable():
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    assert {'describe_node_type', 'bpy_api_lookup', 'export_scene'} <= tools.keys()
    assert tools['export_scene'].inputSchema['properties']['overwrite']['default'] is False
    assert len(tools) == 48


@pytest.mark.parametrize('command', ['describe_node_type', 'bpy_api_lookup'])
def test_inspection_retries_once(command):
    connection = Connection('localhost', 1)
    connection._send_command_locked = Mock(side_effect=[ConnectionError(), {'ok': True}])
    assert connection.send_command(command) == {'ok': True}
    assert connection._send_command_locked.call_count == 2


def test_export_never_replayed():
    connection = Connection('localhost', 1)
    connection._send_command_locked = Mock(side_effect=ConnectionError())
    with pytest.raises(ConnectionError, match='outcome may be unknown'):
        connection.send_command('export_scene', {'filepath': '/tmp/output.glb'})
    connection._send_command_locked.assert_called_once()


def test_python_traceback_survives_tool_wrapper(monkeypatch):
    connection = Mock()
    connection.send_command.side_effect = RuntimeError(json.dumps({
        'exception_type': 'ValueError', 'message': 'example', 'traceback': 'line 2: example',
    }))
    monkeypatch.setattr(server, 'get_blender_connection', lambda: connection)
    # Avoid telemetry wrappers; exercise the actual tool function itself.
    import inspect
    result = asyncio.run(inspect.unwrap(server.execute_blender_code)(None, 'bad code'))
    assert 'ValueError: example' in result and 'line 2' in result
