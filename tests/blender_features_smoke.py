"""Real Blender integration for inspection and guarded GLB/FBX export.
Run in a disposable --background --factory-startup process.
"""
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace

import bpy

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('feature_test_addon', root / 'addon.py')
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
server = addon.BlenderMCPServer()
initial_groups = set(bpy.data.node_groups.keys())
for name, overrides in [('ShaderNodeMix', {'data_type': 'RGBA'}),
                        ('GeometryNodeSetPosition', {}),
                        ('ShaderNodeBsdfPrincipled', {})]:
    result = server.describe_node_type(name, overrides)
    assert 'error' not in result, result
    json.dumps(result, allow_nan=False)
    assert result['inputs'] and 'is_unavailable' in result['inputs'][0]
    assert set(bpy.data.node_groups.keys()) == initial_groups
bad = server.describe_node_type('ShaderNodeMix', {'not_a_property': 3})
assert bad['warnings']
assert set(bpy.data.node_groups.keys()) == initial_groups
assert 'error' in server.describe_node_type('MissingNode')
for query in ['ShaderNodeMix', 'ShaderNodeMix.data_type', 'Object.ray_cast',
              'bpy.ops.mesh.primitive_cube_add']:
    result = server.bpy_api_lookup(query)
    assert 'error' not in result, result
    json.dumps(result, allow_nan=False)
try:
    server.execute_code('x = 1\nraise ValueError("diagnostic test")')
    raise AssertionError('Expected script failure')
except Exception as exc:
    detail = json.loads(str(exc))
    assert detail['exception_type'] == 'ValueError'
    assert 'line 2' in detail['traceback'] and detail['message'] == 'diagnostic test'

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add()
first = bpy.context.object
first.name = 'ExportParent'
bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))
child = bpy.context.object
child.name = 'ExportChild'
child.parent = first
bpy.ops.mesh.primitive_cube_add(location=(6, 0, 0))
unrelated = bpy.context.object
unrelated.name = 'KeepEditing'
bpy.ops.object.mode_set(mode='EDIT')
def editing_state():
    return (sorted(o.name for o in bpy.context.selected_objects),
            bpy.context.view_layer.objects.active.name, bpy.context.object.mode)
state = editing_state()
with tempfile.TemporaryDirectory(prefix='blendermcp-feature-smoke-') as tmp:
    tmp = Path(tmp)
    for fmt in ['glb', 'fbx']:
        output = tmp / ('model.' + fmt)
        report = server.export_scene(str(output), format=fmt, object_names=[first.name])
        assert report['bytes'] == output.stat().st_size > 100
        assert set(report['exported']) == {first.name, child.name}
        assert editing_state() == state
        data = output.read_bytes()
        if fmt == 'glb':
            assert data[:4] == b'glTF'
            length, kind = struct.unpack('<II', data[12:20])
            assert kind == 0x4e4f534a
            gltf = json.loads(data[20:20+length])
            assert {n['name'] for n in gltf['nodes']} == {first.name, child.name}
        else:
            assert data.startswith(b'Kaydara FBX Binary')
        try:
            server.export_scene(str(output), format=fmt)
            raise AssertionError('Overwrite allowed without flag')
        except FileExistsError:
            pass
        assert output.read_bytes() == data and editing_state() == state
        server.export_scene(str(output), format=fmt, selection_only=True, overwrite=True)
        assert editing_state() == state
    # Simulate exporter failure AFTER changing the user's selection and mode.
    # Real object operations still run; only the file exporter is replaced.
    def failed_export(**kwargs):
        Path(kwargs['filepath']).write_bytes(b'partial')
        raise RuntimeError('injected export failure')
    fake_ops = SimpleNamespace(object=bpy.ops.object,
                               export_scene=SimpleNamespace(gltf=failed_export))
    addon.bpy = SimpleNamespace(context=bpy.context, ops=fake_ops)
    protected = tmp / 'protected.glb'
    protected.write_bytes(b'keep original')
    try:
        server.export_scene(str(protected), object_names=[first.name], overwrite=True)
        raise AssertionError('Expected exporter failure')
    except RuntimeError as exc:
        assert 'injected' in str(exc)
    assert protected.read_bytes() == b'keep original'
    assert editing_state() == state
    # A competing writer between validation and publication must also survive.
    raced = tmp / 'raced.glb'
    def raced_export(**kwargs):
        Path(kwargs['filepath']).write_bytes(b'new file')
        raced.write_bytes(b'other writer')
        return {'FINISHED'}
    fake_ops.export_scene.gltf = raced_export
    try:
        server.export_scene(str(raced), object_names=[first.name])
        raise AssertionError('Competing output overwritten')
    except FileExistsError:
        pass
    assert raced.read_bytes() == b'other writer' and editing_state() == state
    assert not list(tmp.glob('.blendermcp-export-*'))
    addon.bpy = bpy
print('FEATURE_SMOKE_PASSED: inspection, traceback, GLB/FBX, state restoration, failure, race')
