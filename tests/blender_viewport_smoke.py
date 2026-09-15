"""Blender integration checks for viewport edits independent of the camera."""
import bpy, importlib.util, sys
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('blender_viewport_test',root/'addon.py')
mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
server=mod.BlenderMCPServer()
scene=bpy.context.scene;camera=scene.camera
before=[list(row) for row in camera.matrix_world]
selected=[o.name for o in bpy.context.selected_objects]
prefs=bpy.context.preferences.inputs.view_rotate_method
state=server.get_viewport();wi=state['window_index'];ai=state['area_index']
area=bpy.context.window_manager.windows[wi].screen.areas[ai]
area.type='IMAGE_EDITOR'
try:
 server.set_viewport(wi,ai,view='INVALID');raise AssertionError('invalid view accepted')
except ValueError:pass
assert area.type=='IMAGE_EDITOR'
try:
 server.set_viewport(wi,ai,rotation_quaternion=[0,0,0,0]);raise AssertionError('zero quaternion accepted')
except ValueError:pass
assert area.type=='IMAGE_EDITOR'
state=server.set_viewport(wi,ai,view='CAMERA',shading='SOLID',overlays=False)
assert state['view']=='CAMERA' and not state['lock_camera']
state=server.frame_viewport(['Cube'],wi,ai)
assert state['view']=='ORTHO'
assert Vector(state['pivot']).length<1e-6
assert state['distance']>1
state=server.set_viewport(wi,ai,pivot=[2,3,4],rotation_quaternion=[2,0,0,0],distance=5)
assert state['pivot']==[2,3,4] and state['rotation_quaternion']==[1,0,0,0]
assert state['distance']==5
state=server.set_viewport(wi,ai,view='CAMERA')
assert state['camera_name']==camera.name
assert before==[list(row) for row in camera.matrix_world]
assert selected==[o.name for o in bpy.context.selected_objects]
assert prefs==bpy.context.preferences.inputs.view_rotate_method
print('BLENDER_VIEWPORT_SMOKE_PASSED')
