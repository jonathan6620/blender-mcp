# Interactive viewing and navigation

Use this reference when showing an interactive model, returning to a publication
camera, or diagnosing awkward rotation. A saved render camera and the viewport
are separate state. `set_camera` and `frame_objects` do not frame free orbit.

## Inspect before adjusting

Start with `get_viewport`: it returns window/area indices, editor type, view
mode, world-space pivot, distance, quaternion, camera lock, camera name and
navigation preferences. Pass window/area indices to target a specific view;
otherwise the active window's largest 3D/Image Editor area is selected.

Use `set_viewport` for view mode, world-space pivot, distance, quaternion
(`w,x,y,z`), shading and overlays. It can convert an Image Editor to a 3D area
and disables camera lock. `frame_viewport` centres and fits evaluated world
bounds while preserving rotation and selection. It defaults to free orthographic
viewing. Neither tool moves the render camera or saves global preferences.

Python is needed only for remaining gaps, such as changing navigation
preferences or scene-light preview toggles. For those operations:

Use `bpy.context.temp_override(area=area, region=region)` for operators that need
VIEW_3D context, with the area's `WINDOW` region. Prefer direct data access when
it avoids an unnecessary operator. Do not assume the first area is the viewport.
When multiple windows or candidate areas make the target uncertain, identify the
one showing the requested scene.

## Show the publication camera or free orbit

Use `set_viewport(view='CAMERA')` to show an interactive model at the render
camera composition, including when an Image Editor was showing a still. Supply
`camera_name` to use a local viewport camera without changing the scene's active
render camera. Camera lock is disabled so orbiting cannot alter the composition. Numpad 0 toggles the active camera view with Blender's default keymap.

For free orbit, use `frame_viewport(object_names=[...], view='ORTHO')` (or
`'PERSP'`) to fit the intended geometry's **world bounds**. Imported objects can have their origin far from their visible geometry.
Use evaluated bounds for procedural geometry. Preserve the user's current
orientation and zoom when only recentering is requested. When deliberately
starting from the publication view, read `get_camera`, convert its world rotation to a quaternion and pass it as
`rotation_quaternion` to `set_viewport`, then use `frame_viewport` for framing.

`frame_objects` changes the render camera; do not call it merely to fix an orbit
pivot. `bpy.ops.view3d.view_selected()` can frame an existing meaningful selection
with the proper context, but may change zoom and relies on selection state.

## Navigation choices and persistence

Turntable keeps a consistent world-up direction; Trackball permits unrestricted
rotation and often suits molecules. Inspect the current setting before
attributing awkward rotation to it. Other causes include an off-centre pivot,
clipping, orbit-around-selection, camera lock, input mappings or slow shading.

The user in this workflow chose **Trackball** as their saved default. Honour that
preference; do not impose it on unrelated users. To set it for the current run:

```python
import bpy
bpy.context.preferences.inputs.view_rotate_method = 'TRACKBALL'
```

Call `bpy.ops.wm.save_userpref()` when the user asks to make the preference
persistent. It saves user preferences globally, including any other pending
preference changes. The scene's orbit centre is separate from this preference;
recompute it for the model being viewed. `use_rotate_around_active` makes
selection affect the pivot, so enable it only when that behaviour is desired.
Automatic perspective switching may also change ORTHO to PERSP while orbiting.

With Blender's default mouse keymap: middle-drag rotates, Shift-middle-drag pans,
and the wheel zooms. Check custom keymaps, mouse emulation and trackpad input
before prescribing alternate shortcuts.

## Shading and screenshot limitations

Material Preview (`set_viewport(shading='MATERIAL')`) is useful for responsive
inspection of attribute colours. `use_scene_lights` and `use_scene_world` select
the scene's lighting/environment. Rendered mode (`'RENDERED'`) gives engine-based
feedback but can be slower; adjust preview sampling only when warranted.

In our Blender 5.2.1 session, the offscreen screenshot tool returned black for a
Cycles Rendered viewport while Material Preview captured the model. A black
screenshot therefore did not prove the geometry was absent. Inspect visibility,
area/shading state and capture method; use Material Preview for navigation or
`get_render_image` for the finished Cycles result. Do not change final render
materials or lighting merely to repair a viewport capture.

Official reference: [Blender navigation preferences](https://docs.blender.org/manual/en/5.2/editors/preferences/navigation.html).
