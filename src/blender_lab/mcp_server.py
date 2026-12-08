from mcp.server.fastmcp import FastMCP

from blender_lab.bridge.client import BlenderClient
from blender_lab.config import Settings
from blender_lab.tools import basic, camera, objects, profiles, render

INSTRUCTIONS = """\
Blender Lab builds true-scale scenes in a running Blender and renders them.

Start with blender_status to confirm Blender is reachable.
Blender scene units are metres by default: convert millimetres to metres (divide by 1000)
when writing bpy code yourself, and read sizes back to verify nothing is 10x off.
execute_blender_code runs arbitrary Python inside Blender. Assign a dict to `result` to
return data. Prefer a dedicated tool when one exists.

create_object builds a box or a cylinder at true size from millimetres, with its origin at the
centre of its base, and returns the size read back from Blender.

create_camera adds a camera with real optics (focal length and sensor width in millimetres) and
aims it at an object or a point. frame_offset_pct places the target in the image as a percent of
the half frame from its centre: (0, 0) is centred, (70, 50) is right of centre and above it, and
100 is an edge. It returns whether the whole object is inside the frame.

render_camera renders through a camera and saves the image under out/<project>/ as a numbered
file with a json of the camera pose, optics and aim beside it. Pick the image format, the engine
and the device; cycles on the cpu is the default.

Device profiles give a camera the real lens of a phone. list_profiles shows them, and
create_camera(profile="iphone_15_pro", lens="tele") takes the focal length, sensor, resolution and
aperture from it; explicit arguments override the profile. The aperture sets the depth of field,
focused on the target. profile_from_photo builds your own profile from the EXIF of a jpeg from your
phone, and save_profile stores one from typed values.
"""


def create_server(settings: Settings | None = None, client: BlenderClient | None = None) -> FastMCP:
    settings = settings or Settings()
    client = client or BlenderClient.from_settings(settings)
    profiles_dir = settings.profiles_dir or settings.root / "assets" / "profiles"
    server = FastMCP("blender-lab", instructions=INSTRUCTIONS)
    basic.register(server, client, settings)
    objects.register(server, client)
    camera.register(server, client, profiles_dir)
    profiles.register(server, profiles_dir)
    render.register(server, client, settings)
    return server
