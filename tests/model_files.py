import base64
import json
import struct
from pathlib import Path

# every side differs, so a swapped or flipped axis changes the readback
BOX_MM = (100.0, 200.0, 300.0)
MM_PER_UNIT = {"mm": 1.0, "cm": 10.0, "m": 1000.0}
QUADS = [(1, 2, 4, 3), (5, 7, 8, 6), (1, 5, 6, 2), (2, 6, 8, 4), (4, 8, 7, 3), (3, 7, 5, 1)]
TRIANGLES = [0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1]
TRIANGLES += [1, 5, 7, 1, 7, 3, 3, 7, 6, 3, 6, 2, 2, 6, 4, 2, 4, 0]
GLB_MAGIC, GLB_VERSION, JSON_CHUNK, BIN_CHUNK = 0x46546C67, 2, 0x4E4F534A, 0x004E4942
ALIGN = 4


def _y_up_box(size: tuple[float, float, float], base: float = 0.0) -> list[tuple[float, ...]]:
    # files are Y up with -Z forward, so Blender's depth axis is the file's negative Z
    width, depth, height = size
    return [
        (sx * width / 2, z, -sy * depth / 2)
        for z in (base, base + height)
        for sy in (-1, 1)
        for sx in (-1, 1)
    ]


def _obj_part(name: str, corners: list[tuple[float, ...]], first: int) -> str:
    lines = [f"o {name}"] + [f"v {x!r} {y!r} {z!r}" for x, y, z in corners]
    lines += ["f " + " ".join(str(first + i) for i in quad) for quad in QUADS]
    return "\n".join(lines) + "\n"


def write_box_obj(folder: Path, unit: str, name: str = "box") -> Path:
    per = MM_PER_UNIT[unit]
    size = (BOX_MM[0] / per, BOX_MM[1] / per, BOX_MM[2] / per)
    path = folder / f"{name}_{unit}.obj"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_obj_part("box", _y_up_box(size), 0))
    return path


# a 400 x 400 mm seat 50 mm thick on a 50 x 50 x 450 mm leg, written in mm
def write_stool_obj(folder: Path) -> Path:
    seat = _obj_part("seat", _y_up_box((400, 400, 50), base=450), 0)
    leg = _obj_part("leg", _y_up_box((50, 50, 450)), 8)
    path = folder / "stool.obj"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(seat + leg)
    return path


def _gltf(with_mesh: bool, twin: bool = False) -> tuple[dict[str, object], bytes]:
    # the box is stored at half size under a node scaled by 2, so node transforms must be baked
    corners = _y_up_box((BOX_MM[0] / 2000, BOX_MM[1] / 2000, BOX_MM[2] / 2000))
    vertices = b"".join(struct.pack("<3f", *corner) for corner in corners)
    indices = struct.pack(f"<{len(TRIANGLES)}H", *TRIANGLES)
    data = vertices + indices
    child: dict[str, object] = {"name": "part", "mesh": 0} if with_mesh else {"name": "part"}
    # a twin shares the mesh 0.2 m to the side, 0.4 m once the root's scale applies
    twins = [{"name": "twin", "mesh": 0, "translation": [0.2, 0, 0]}] if twin else []
    document: dict[str, object] = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"name": "root", "scale": [2, 2, 2], "children": list(range(1, 2 + len(twins)))},
            child,
            *twins,
        ],
        "buffers": [{"byteLength": len(data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertices)},
            {"buffer": 0, "byteOffset": len(vertices), "byteLength": len(indices)},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": len(corners),
                "type": "VEC3",
                "min": [min(c[i] for c in corners) for i in range(3)],
                "max": [max(c[i] for c in corners) for i in range(3)],
            },
            {"bufferView": 1, "componentType": 5123, "count": len(TRIANGLES), "type": "SCALAR"},
        ],
    }
    if with_mesh:
        document["meshes"] = [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}]
    return document, data


def write_box_gltf(
    folder: Path, name: str = "box", *, with_mesh: bool = True, twin: bool = False
) -> Path:
    document, data = _gltf(with_mesh, twin)
    uri = "data:application/octet-stream;base64," + base64.b64encode(data).decode()
    buffers: list[dict[str, object]] = [{"byteLength": len(data), "uri": uri}]
    path = folder / f"{name}.gltf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document | {"buffers": buffers}))
    return path


def _chunk(kind: int, payload: bytes, pad: bytes) -> bytes:
    payload += pad * (-len(payload) % ALIGN)
    return struct.pack("<2I", len(payload), kind) + payload


def write_box_glb(folder: Path, name: str = "box") -> Path:
    document, data = _gltf(with_mesh=True)
    body = _chunk(JSON_CHUNK, json.dumps(document).encode(), b" ") + _chunk(BIN_CHUNK, data, b"\0")
    path = folder / f"{name}.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<3I", GLB_MAGIC, GLB_VERSION, 12 + len(body)) + body)
    return path
