# Blender Lab MCP add-on (vendored)

- Package: mcp-1.0.3.zip, extension id `mcp`, version 1.0.3, requires Blender 5.1 or newer
- Source: Blender Lab, https://www.blender.org/lab/mcp-server/ (repository: https://projects.blender.org/lab/blender_mcp)
- License: GPL-3.0-or-later (SPDX headers inside the archive; text at https://www.gnu.org/licenses/gpl-3.0.html). The archive is unmodified.
- Integrity: SHA256SUMS holds the checksum, verified by CI before install.

This is the Blender-side half of the connection. It listens on a TCP socket (default localhost:9876) and runs the Python code it receives, so keep it bound to localhost.

Install into a local Blender:

    blender --background --command extension install-file -r user_default -e src/syren/vendor/blender-lab-mcp/mcp-1.0.3.zip

Run headless:

    blender --background --online-mode --command blender_mcp --port 9876

Upgrading means replacing the zip, the checksum and this file in one commit, then running the integration tests.
