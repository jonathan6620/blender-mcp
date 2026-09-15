"""Run with Blender --background --factory-startup --python this_file.
Uses a disposable scene and checks the real bpy APIs, including render children.
"""
import importlib.util
import sys
import tempfile
import time
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix
from bpy_extras.object_utils import world_to_camera_view

root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('blender_mcp_test_addon',root/'addon.py')
addon=importlib.util.module_from_spec(spec);sys.modules[spec.name]=addon;spec.loader.exec_module(addon)
server=addon.BlenderMCPServer()
s=bpy.context.scene
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add();obj=bpy.context.object
obj.name='TestMesh'
cam=bpy.data.objects.new('TestCamera',bpy.data.cameras.new('TestCamera'))
s.collection.objects.link(cam);s.camera=cam;cam.location=(0,0,10);cam.data.type='ORTHO'
bpy.context.view_layer.update()
original=server.get_camera()
server.camera_view('save','before')
server.set_camera(ortho_scale=8,shift_x=.2)
server.camera_view('restore','before')
assert server.get_camera()==original
try:
 server.set_camera(ortho_scale=12,shift_x=float('nan'))
 raise AssertionError('NaN accepted')
except ValueError: pass
assert server.get_camera()==original
try:
 server.set_camera(matrix_world=[[2,0,0,0],[0,1,0,0],[0,0,1,10],[0,0,0,1]])
 raise AssertionError('Scale accepted')
except ValueError: pass
for x,y in [(640,320),(320,640),(400,400)]:
 s.render.resolution_x=x;s.render.resolution_y=y
 for sensor_fit in ['AUTO','HORIZONTAL','VERTICAL']:
  cam.data.sensor_fit=sensor_fit
  server.frame_objects([obj.name],margin=1.2)
  for v in obj.data.vertices:
   q=world_to_camera_view(s,cam,obj.matrix_world@v.co)
   assert 0<q.x<1 and 0<q.y<1,(x,y,sensor_fit,tuple(q))
mat=bpy.data.materials.new('TestMaterial');mat.use_nodes=True;obj.data.materials.append(mat)
server.set_material_color(mat.name,[.5,.25,1])
color=mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value
assert abs(color[0]-.21404114)<1e-6
assert abs(color[2]-1)<1e-6
bsdf=mat.node_tree.nodes['Principled BSDF'];rgb=mat.node_tree.nodes.new('ShaderNodeRGB')
mat.node_tree.links.new(rgb.outputs[0],bsdf.inputs['Base Color'])
try:
 server.set_material_color(mat.name,[1,0,0]);raise AssertionError('Linked socket overwritten')
except ValueError: pass
assert len(mat.node_tree.links)==2
attr=obj.data.attributes.new(name='res_id',type='INT',domain='POINT')
values=np.arange(len(obj.data.vertices),dtype=np.int32);attr.data.foreach_set('value',values)
server.set_attribute_gradient(obj.name,'res_id',[[0,0,0],[1,1,1]],value_range=[0,7])
colors=np.empty(len(values)*4,dtype=np.float32);obj.data.color_attributes['Color'].data.foreach_get('color',colors)
colors=colors.reshape(-1,4)
assert np.allclose(colors[0],[0,0,0,1]) and np.allclose(colors[-1],[1,1,1,1])
assert np.all(np.diff(colors[:,0])>0)
coords=np.array([v.co[:] for v in obj.data.vertices])
try:
 server.set_attribute_gradient(obj.name,'res_id',[[0,0,0],[2,1,1]])
 raise AssertionError('Invalid RGB accepted')
except ValueError:pass
assert np.array_equal(coords,np.array([v.co[:] for v in obj.data.vertices]))
s.render.engine='CYCLES';s.cycles.samples=2
with tempfile.TemporaryDirectory(prefix='blendermcp-smoke-') as tmp:
 output=Path(tmp)/'render.png'
 old_path=bpy.data.filepath;old_settings=(s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.render.filepath)
 t=time.monotonic();job=server.start_render(str(output),64,64,1)
 assert time.monotonic()-t<15
 assert bpy.data.filepath==old_path
 assert old_settings==(s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.render.filepath)
 assert job['state']=='running'
 # Real scene queries still work while the child renders.
 assert server.get_camera()['name']=='TestCamera'
 deadline=time.monotonic()+90
 while job['state']=='running' and time.monotonic()<deadline:
  time.sleep(.2);job=server.get_render_job(job['job_id'])
 assert job['state']=='completed',job
 assert output.read_bytes().startswith(b'\x89PNG')
 preview=server.get_render_image(job['job_id'],32)
 assert preview['width']==32 and preview['height']==32
 try:
  server.start_render(str(output),64,64,1);raise AssertionError('Output overwritten')
 except ValueError: pass
 server.remove_render_job(job['job_id']);assert output.exists()
 cancel=server.start_render(str(Path(tmp)/'cancel.png'),4096,4096,1024)
 try:
  server.start_render(str(Path(tmp)/'second.png'),64,64,1);raise AssertionError('Concurrent render allowed')
 except ValueError: pass
 cancel=server.cancel_render(cancel['job_id']);assert cancel['state']=='cancelled'
 server.remove_render_job(cancel['job_id'])
 assert not server.list_render_jobs()['jobs']
print('BLENDER_SCENE_SMOKE_PASSED',flush=True)
