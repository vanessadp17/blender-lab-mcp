# 0070. A server and a client for programs

- Status: Partly accepted
- Date: 2026-12-13
- Implemented: No
- Commits: none

## Context

Syren can only be used by an AI client that starts `syren mcp serve` on the computer where Blender runs. It should also work for programs, and from another computer: Blender and syren on one machine with clients elsewhere, or a program on one machine that uses Blender on another.

Renders are files on the disk of Blender, and syren opens them. Placing Blender and syren on different machines would break that, and would put a connection that runs any code on the network.

## Decision

Syren always runs beside Blender, joined to it by the private channel (0069). Every other machine is a client of that syren. MCP and the API for programs both end in the same requests to Blender.

There are two ways in, with a command each:

- `syren mcp serve` is for an AI on the same machine, which starts and stops it (0071).
- `syren host` is the network server. It runs until it is stopped, so it gets a stop command.

`syren host` is a ready-made use of the module `syren.server`. A program can build its own server from that module and react to each frame:

```python
server = Server(http="1.1", api="ws", delivery="all", buffer=8, mcp=True)


@server.on_frame
def logic(frame): ...


server.run()
```

| Setting | Values | Meaning |
|---|---|---|
| `http` | `1.1` (default), `2`, `auto` | `auto` takes both |
| `api` | `ws` (default), `rest` | `ws` with `http="2"` is refused with an explanation |
| `delivery` | `all` (default), `latest` | `all` gives every client every frame, `latest` never waits |
| `buffer` | frames | how far a client may fall behind with `all` |
| `mcp` | off (default), on | lets remote AIs in at the same address and login |

With `all`, a full buffer pauses the run until the slowest client catches up. A client that is silent for too long is dropped, so it cannot stop the run for good. A client may ask for `latest` on any server, because that never slows the others.

`syren.client` is the other end. `Client()` uses the Blender on this machine and needs no server. `Client("https://...")` uses a server.

On the same machine `frames()` reads the ring in shared memory (0074), and elsewhere it uses the network. The server copies a frame out of the ring, frees its slot, encodes it once and sends the same bytes to every client, so a slow network fills the buffer of the server and not the ring.

The server runs on granian, which is written in Rust, with the Starlette that the MCP library already brings. It is an optional extra, `syren[server]`, so a local install stays as it is. Our client asks for a large HTTP/2 window.

The server listens on this computer unless told otherwise. Encryption, login and permissions are settled in an ADR of their own, and the server does not listen on a network before they exist.

## Not confirmed yet

Proposed, and to be confirmed before they are built:

- Syren always runs beside Blender, and every other machine is a client.
- The command name `syren host`, and its stop command.
- The defaults in the table, and `auto` as a value of `http`.
- Granian, and the server as the optional extra `syren[server]`.
- `Client()` without an address for the Blender on the same machine.

## Consequences

One 33 MB frame, encrypted, on one computer with no real network between:

| Server | HTTP/1.1 | HTTP/2, 64 KB window | HTTP/2, 32 MB window |
|---|---|---|---|
| hypercorn, pure Python | 124 ms | 313 ms | 122 ms |
| granian, Rust | 80 ms | 100 ms | 57 ms |

Other HTTP/2 clients have to raise the window themselves, so this has to be documented. A WebSocket took 220 to 250 ms with a Python client. On a real gigabit network such a frame needs about 0.3 s for each client, so remote frames need compression or a lower resolution.

In granian 2.8, REST, WebSocket and MCP worked together in one process that also held our own code, and it stopped cleanly. Its makers call running it inside another program experimental, so its version is pinned and a test covers start, all three and stop. The server is an ordinary ASGI app, so uvicorn can replace granian at the cost of HTTP/2.
