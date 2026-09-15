# Interactive viewing and navigation

Use this reference when showing an interactive model, returning to a publication
camera, or diagnosing awkward rotation. A saved render camera and the viewport
are separate state. `set_camera` and `frame_objects` do not frame free orbit.

## Inspect before adjusting

Through `execute_blender_code`, inspect the intended window/screen, its VIEW_3D
or IMAGE_EDITOR areas, the active camera, `region_3d.view_perspective`,
`view_location`, `view_distance`, `view_rotation`, `space.lock_camera`, and
navigation preferences. A timer/socket command may not have the same context as
a mouse operator; select the intended area explicitly.

Use `bpy.context.temp_override(area=area, region=region)` for operators that need
VIEW_3D context, with the area's `WINDOW` region. Prefer direct data access when
it avoids an unnecessary operator. Do not assume the first area is the viewport.
When multiple windows or candidate areas make the target uncertain, identify the
one showing the requested scene.

## Show the publication camera or free orbit

To show an interactive model where a render image was displayed, change the
chosen area to `VIEW_3D` and then obtain its new `spaces.active`. For the render
camera composition, set `space.region_3d.view_perspective = 'CAMERA'`. Keep
`space.lock_camera = False` unless the user intends viewport navigation to edit
the camera. Numpad 0 toggles the active camera view with Blender's default keymap.

For free orbit, set `view_perspective` to `ORTHO` or `PERSP` as appropriate and
place `view_location` at the centre of the intended object's or group's **world
bounds**. Imported objects can have their origin far from their visible geometry.
Use evaluated bounds for procedural geometry. Preserve the user's current
orientation and zoom when only recentering is requested. When deliberately
starting from the publication view, use the camera world rotation quaternion
for `view_rotation`, then choose a framing distance from the geometry bounds.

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

Material Preview (`space.shading.type = 'MATERIAL'`) is useful for responsive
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
