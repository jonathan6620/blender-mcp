"""Open only in a separate benchmark Blender process; never the user's work window.
BLENDER_BENCHMARK_PORT and BLENDER_BENCHMARK_TOKEN identify this disposable session.
"""

import os
import sys
import importlib.util
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[2]
# Avoid starting the installed user add-on; this file is invoked with factory preferences.
spec = importlib.util.spec_from_file_location(
    "blender_benchmark_addon", ROOT / "addon.py"
)
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
original_start = addon.BlenderMCPServer.start
addon.BlenderMCPServer.start = lambda self: None
addon.register()
addon.BlenderMCPServer.start = original_start
# Suppress auto-start until the isolated port has been selected.
server = bpy.types.blendermcp_server
server.stop()
server.port = int(os.environ.get("BLENDER_BENCHMARK_PORT", "8876"))
server.start()
bpy.context.scene["_biomolecular_benchmark_fixture"] = os.environ[
    "BLENDER_BENCHMARK_TOKEN"
]
print("BIOMOLECULAR_BENCHMARK_READY", server.port, flush=True)
