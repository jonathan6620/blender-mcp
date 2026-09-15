"""Evaluate typed Blender MCP workflows in a disposable GUI Blender process.
Run with this repository's Python environment (mcp installed).
"""

import argparse
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import time
import uuid
import zlib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PROMPT = "Evaluate the ChimeraX-inspired biomolecular benchmark in an isolated Blender scene."


def validate_png(data, expected):
    """Check dimensions plus decoded alpha; not a visual quality score."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    offset = 8
    compressed = b""
    width = height = color = None
    while offset < len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        tag = data[offset + 4 : offset + 8]
        payload = data[offset + 8 : offset + 8 + length]
        if tag == b"IHDR":
            width, height, depth, color, *_ = struct.unpack(">IIBBBBB", payload)
            assert depth == 8 and color == 6, (depth, color)
        if tag == b"IDAT":
            compressed += payload
        offset += length + 12
    assert [width, height] == expected, (width, height, expected)
    raw = zlib.decompress(compressed)
    stride = width * 4
    previous = bytearray(stride)
    nonempty = 0
    pixel_hash = hashlib.sha256()
    for y in range(height):
        start = y * (stride + 1)
        kind = raw[start]
        row = bytearray(raw[start + 1 : start + 1 + stride])
        for i in range(stride):
            a = row[i - 4] if i >= 4 else 0
            b = previous[i]
            c = previous[i - 4] if i >= 4 else 0
            if kind == 1:
                predictor = a
            elif kind == 2:
                predictor = b
            elif kind == 3:
                predictor = (a + b) // 2
            elif kind == 4:
                p = a + b - c
                distances = [abs(p - a), abs(p - b), abs(p - c)]
                predictor = [a, b, c][distances.index(min(distances))]
            elif kind == 0:
                predictor = 0
            else:
                raise AssertionError("Unknown PNG filter")
            row[i] = (row[i] + predictor) % 256
        nonempty += sum(row[i] > 0 for i in range(3, stride, 4))
        pixel_hash.update(row)
        previous = row
    assert 0 < nonempty < width * height, nonempty
    return {
        "width": width,
        "height": height,
        "nontransparent_pixels": nonempty,
        "pixel_sha256": pixel_hash.hexdigest(),
    }


def camera_equal(a, b):
    return (
        max(
            abs(x - y)
            for ar, br in zip(a["matrix_world"], b["matrix_world"])
            for x, y in zip(ar, br)
        )
        < 1e-5
        and abs(a["ortho_scale"] - b["ortho_scale"]) < 1e-5
    )


async def evaluate(args, token, report):
    env = dict(
        os.environ,
        BLENDER_HOST="127.0.0.1",
        BLENDER_PORT=str(args.port),
        DISABLE_TELEMETRY="true",
    )
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "blender_mcp.server"], env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            schemas = (await session.list_tools()).tools
            names = {t.name for t in schemas}
            report["tool_names"] = sorted(names)
            trace = []

            async def call(name, params=None):
                begin = time.monotonic()
                result = await session.call_tool(
                    name, dict(params or {}, user_prompt=PROMPT)
                )
                trace.append(
                    {
                        "tool": name,
                        "seconds": round(time.monotonic() - begin, 4),
                        "is_error": bool(result.isError),
                    }
                )
                if result.isError:
                    raise RuntimeError(str(result.content))
                if name == "get_render_image":
                    return result
                value = result.structuredContent
                value = (
                    value if value is not None else json.loads(result.content[0].text)
                )
                if isinstance(value, dict) and isinstance(value.get("result"), str):
                    try:
                        return json.loads(value["result"])
                    except json.JSONDecodeError:
                        pass
                return value

            async def probe(code):
                value = await call(
                    "execute_blender_code", {"code": "import bpy,json\n" + code}
                )
                text = value["result"]
                return json.loads(
                    text.split("Code executed successfully:", 1)[1].strip()
                )

            # Refuse mutations unless this is the process launched for this run.
            identity = await probe(
                "print(json.dumps({'token':bpy.context.scene.get('_biomolecular_benchmark_fixture'),'file':bpy.data.filepath,'blender':bpy.app.version_string}))"
            )
            assert identity["token"] == token, (
                "Refusing to mutate an unmarked user scene"
            )
            report["fixture_identity"] = identity
            fixture = await probe(
                "import hashlib\nprint(json.dumps({o.name:{'vertices':len(o.data.vertices),'sha256':hashlib.sha256(b''.join(__import__('struct').pack('fff',*v.co) for v in o.data.vertices)).hexdigest(),'attributes':[a.name for a in o.data.attributes],'matrix_world':[list(row) for row in o.matrix_world]} for o in bpy.context.scene.objects if o.type=='MESH'}))"
            )
            expected = {"FGFR4_D3_A_render": 41206, "mb7_B_render": 6332}
            assert {n: v["vertices"] for n, v in fixture.items()} == expected, fixture
            report["fixture_preflight"] = fixture
            baseline = await call("get_camera")
            report["cases"] = []

            async def scene_inventory():
                scene = await call("get_scene_info")
                objects = [
                    await call("get_object_info", {"object_name": name})
                    for name in expected
                ]
                assert all(name in json.dumps(scene) for name in expected)
                assert all(
                    info["name"] == name and info["mesh"]["vertices"] == count
                    for (name, count), info in zip(expected.items(), objects)
                )
                return {
                    "objects": list(expected),
                    "inventory_scope": "baked display geometry",
                }

            async def molecular_palette():
                await call("get_materials", {"object_name": "FGFR4_D3_A_render"})
                rgb = [0.99, 0.89, 0.62]
                result = await call(
                    "set_material_color",
                    {
                        "material_name": "FGFR4 warm yellow",
                        "color_srgb": rgb,
                        "node_name": "Mix (Legacy)",
                        "input_index": 2,
                    },
                )
                expected_linear = [
                    v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                    for v in rgb
                ]
                actual = await probe(
                    "print(json.dumps(list(bpy.data.materials['FGFR4 warm yellow'].node_tree.nodes['Mix (Legacy)'].inputs[2].default_value)))"
                )
                assert max(abs(a - b) for a, b in zip(actual, expected_linear)) < 1e-6
                return {"srgb": rgb, "actual_linear": actual, "users": result["users"]}

            async def residue_gradient():
                stops = [[0.43, 0.62, 0.80], [0.61, 0.53, 0.76], [0.78, 0.48, 0.74]]
                result = await call(
                    "set_attribute_gradient",
                    {
                        "object_name": "mb7_B_render",
                        "source_attribute": "res_id",
                        "color_stops": stops,
                    },
                )
                values = await probe(
                    "m=bpy.data.objects['mb7_B_render'].data\nprint(json.dumps({'ids':[v.value for v in m.attributes['res_id'].data],'colors':[list(v.color) for v in m.color_attributes['Color'].data]}))"
                )
                low, high = result["value_range"]
                error = 0
                for ident, color in zip(values["ids"], values["colors"]):
                    t = max(0, min(1, (ident - low) / (high - low)))
                    seg = 0 if t <= 0.5 else 1
                    u = t * 2 - seg
                    for k in range(3):
                        v = stops[seg][k] * (1 - u) + stops[seg + 1][k] * u
                        linear = (
                            v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                        )
                        error = max(error, abs(color[k] - linear))
                assert error < 1e-6
                return {
                    "vertices_checked": len(values["ids"]),
                    "max_color_error": error,
                    "range": result["value_range"],
                }

            async def named_camera():
                await call(
                    "camera_view", {"action": "save", "name": "benchmark-publication"}
                )
                try:
                    await call(
                        "set_camera",
                        {"ortho_scale": baseline["ortho_scale"] * 1.3, "shift_x": 0.15},
                    )
                finally:
                    await call(
                        "camera_view",
                        {"action": "restore", "name": "benchmark-publication"},
                    )
                actual = await call("get_camera")
                assert camera_equal(actual, baseline)
                assert abs(actual["shift_x"] - baseline["shift_x"]) < 1e-6
                return {"camera_restored": True, "model_positions_tested": False}

            async def camera_framing():
                try:
                    await call("frame_objects", {"object_names": list(expected)})
                    values = await probe(
                        "from bpy_extras.object_utils import world_to_camera_view\nfrom mathutils import Vector\ns=bpy.context.scene\nprint(json.dumps([list(world_to_camera_view(s,s.camera,o.matrix_world@Vector(p))) for o in s.objects if o.type=='MESH' for p in o.bound_box]))"
                    )
                    assert all(
                        0 <= x <= 1 and 0 <= y <= 1 and z > 0 for x, y, z in values
                    ), values
                finally:
                    await call(
                        "camera_view",
                        {"action": "restore", "name": "benchmark-publication"},
                    )
                return {"projected_corners": len(values), "inside_frame": True}

            async def free_orbit():
                before = await probe(
                    "print(json.dumps([o.name for o in bpy.context.selected_objects]))"
                )
                view = await call("frame_viewport", {"object_names": list(expected)})
                truth = await probe(
                    "from mathutils import Vector\np=[o.matrix_world@Vector(v) for o in bpy.context.scene.objects if o.type=='MESH' for v in o.bound_box]\nprint(json.dumps({'center':[(min(v[i] for v in p)+max(v[i] for v in p))/2 for i in range(3)],'selected':[o.name for o in bpy.context.selected_objects]}))"
                )
                assert (
                    max(abs(a - b) for a, b in zip(view["pivot"], truth["center"]))
                    < 1e-5
                )
                assert view["view"] == "ORTHO" and before == truth["selected"]
                assert camera_equal(await call("get_camera"), baseline)
                await call("set_viewport", {"view": "CAMERA", "shading": "MATERIAL"})
                return {
                    "pivot": view["pivot"],
                    "selection_preserved": True,
                    "camera_preserved": True,
                }

            async def render_retrieve():
                settings = "s=bpy.context.scene\nprint(json.dumps([s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.render.filepath]))"
                before = await probe(settings)
                begin = time.monotonic()
                job = await call(
                    "start_render",
                    {
                        "output_path": str(args.output / "fgfr4.png"),
                        "resolution_x": 512,
                        "resolution_y": 512,
                        "samples": 32,
                        "overwrite": True,
                    },
                )
                start_seconds = time.monotonic() - begin
                try:
                    deadline = time.monotonic() + 180
                    while job["state"] == "running" and time.monotonic() < deadline:
                        await asyncio.sleep(1)
                        job = await call("get_render_job", {"job_id": job["job_id"]})
                    assert job["state"] == "completed", job
                    result = await call(
                        "get_render_image", {"job_id": job["job_id"], "max_size": 512}
                    )
                    block = next(c for c in result.content if c.type == "image")
                    data = base64.b64decode(block.data)
                    (args.output / "mcp_preview.png").write_bytes(data)
                    stats = validate_png(data, [512, 512])
                    source_stats = validate_png(
                        (args.output / "fgfr4.png").read_bytes(), [512, 512]
                    )
                    assert stats["pixel_sha256"] == source_stats["pixel_sha256"], (
                        "Retrieved pixels differ from rendered output"
                    )
                    assert before == await probe(settings)
                    return dict(
                        stats,
                        start_seconds=start_seconds,
                        total_seconds=time.monotonic() - begin,
                        settings_preserved=True,
                    )
                finally:
                    current = await call("get_render_job", {"job_id": job["job_id"]})
                    if current["state"] == "running":
                        await call("cancel_render", {"job_id": job["job_id"]})
                    await call("remove_render_job", {"job_id": job["job_id"]})

            functions = {
                f.__name__: f
                for f in [
                    scene_inventory,
                    molecular_palette,
                    residue_gradient,
                    named_camera,
                    camera_framing,
                    free_orbit,
                    render_retrieve,
                ]
            }
            for case in json.loads((HERE / "cases.json").read_text())["cases"]:
                begin = time.monotonic()
                start = len(trace)
                row = {
                    "id": case["id"],
                    "title": case["title"],
                    "source": case["source"],
                    "recommended_owner": case["recommended_owner"],
                }
                if case["mode"] == "gap_review":
                    row.update(
                        status="gap",
                        reason="No benchmark adapter/validated typed path for this molecular case; scientific equivalence was not exercised. Review this gap when capabilities change.",
                        scientific_acceptance=case["acceptance"],
                    )
                else:
                    missing = set(case["required_tools"]) - names
                    try:
                        assert not missing, f"Missing tools: {missing}"
                        row["evidence"] = await functions[case["id"]]()
                        row["status"] = "pass"
                    except Exception as exc:
                        row.update(status="fail", error=str(exc))
                row["seconds"] = round(time.monotonic() - begin, 3)
                row["calls"] = trace[start:]
                report["cases"].append(row)
                (args.output / "report.json").write_text(
                    json.dumps(report, indent=2) + "\n"
                )
                print(case["id"], row["status"], flush=True)
            after = await probe(
                "import hashlib,struct\nprint(json.dumps({o.name:hashlib.sha256(b''.join(struct.pack('fff',*v.co) for v in o.data.vertices)).hexdigest() for o in bpy.context.scene.objects if o.type=='MESH'}))"
            )
            assert all(
                fixture[name]["sha256"] == digest for name, digest in after.items()
            )
            matrices = await probe(
                "print(json.dumps({o.name:[list(row) for row in o.matrix_world] for o in bpy.context.scene.objects if o.type=='MESH'}))"
            )
            assert all(
                fixture[name]["matrix_world"] == matrix
                for name, matrix in matrices.items()
            )
            report["geometry_unchanged"] = True
            report["summary"] = {
                status: sum(c["status"] == status for c in report["cases"])
                for status in ["pass", "fail", "gap"]
            }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blender", required=True, type=Path)
    parser.add_argument(
        "--fixture",
        required=True,
        type=Path,
        help="Baked FGFR4 .blend from molecular-animation",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "benchmarks/artifacts/biomolecular"
    )
    parser.add_argument("--port", type=int, default=8876)
    args = parser.parse_args()
    args.fixture = args.fixture.resolve()
    args.output = args.output.resolve()
    assert args.fixture.is_file()
    # Refuse to connect to an already occupied target, even a local Blender.
    with socket.socket() as s:
        s.bind(("127.0.0.1", args.port))
    args.output.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    env = dict(
        os.environ, BLENDER_BENCHMARK_PORT=str(args.port), BLENDER_BENCHMARK_TOKEN=token
    )
    report = {
        "schema_version": 1,
        "implementation_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in [
                "addon.py",
                "src/blender_mcp/server.py",
                "benchmarks/biomolecular/run.py",
                "benchmarks/biomolecular/bootstrap.py",
                "benchmarks/biomolecular/cases.json",
            ]
        },
        "fixture_sha256": hashlib.sha256(args.fixture.read_bytes()).hexdigest(),
        "scope": "Typed MCP workflow coverage on a prepared FGFR4 fixture; not ChimeraX scientific or pixel equivalence.",
        "fixture_preparation": "External molecular-animation project; import and representation generation are not credited to Blender MCP.",
        "evaluated_commit": subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    with (args.output / "blender.log").open("wb") as log:
        process = subprocess.Popen(
            [
                str(args.blender),
                "--factory-startup",
                str(args.fixture),
                "--python",
                str(HERE / "bootstrap.py"),
            ],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Benchmark Blender exited; see blender.log")
                try:
                    with socket.create_connection(
                        ("127.0.0.1", args.port), timeout=0.5
                    ):
                        break
                except OSError:
                    time.sleep(0.5)
            else:
                raise TimeoutError("Benchmark listener did not start")
            asyncio.run(evaluate(args, token, report))
        except Exception as exc:
            report["fatal_error"] = str(exc)
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            (args.output / "report.json").write_text(
                json.dumps(report, indent=2) + "\n"
            )
    print(json.dumps(report["summary"]))
    return int(report["summary"]["fail"] > 0)


if __name__ == "__main__":
    sys.exit(main())
