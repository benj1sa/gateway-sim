# gateway-sim

A Python simulation of the inter-process communication (IPC) architecture inside a residential internet gateway running RDK-B — the middleware platform Comcast deploys across tens of millions of xFi gateway devices.

Built as a learning project to understand the systems architecture of CPE (Customer Premises Equipment) before a systems architecture internship at Comcast.

---

## What this simulates

A real RDK-B gateway runs dozens of Linux processes that communicate via RBUS (Comcast's custom IPC bus built on Unix sockets). This project simulates three of those processes and their interactions:

| Process | Simulated by | Role |
|---|---|---|
| WiFi Manager | `wifi_manager.py` | Manages connected clients, signal state, handles join/leave events |
| DHCP Server | `dhcp_server.py` | Allocates and releases IP leases from a pool |
| Diagnostics Agent | `diagnostics_agent.py` | Queries all processes and produces a unified status report |

Communication uses Unix domain sockets — the same mechanism as RBUS — rather than TCP/HTTP, because all processes run on the same device and Unix sockets are orders of magnitude faster (microseconds vs milliseconds, no network stack overhead).

---

## Architecture

```
                    ┌─────────────────────┐
                    │   diagnostics_agent  │
                    └────────┬────────────┘
                             │ queries both
              ┌──────────────┴──────────────┐
              ▼                             ▼
   ┌──────────────────┐         ┌──────────────────┐
   │   wifi_manager   │────────▶│   dhcp_server    │
   │  (server+client) │ alloc/  │   (server)       │
   └──────────────────┘ release └──────────────────┘
```

The WiFi manager is both a server (accepts requests from diagnostics and external events) and a client (calls the DHCP server when clients join or leave). This dual role is what makes concurrency handling necessary.

---

## Message protocol

All communication uses a JSON envelope defined in `protocol.py`:

**Request:**
```json
{
    "method": "get | set | event | allocate | release",
    "id": "uuid-string",
    "params": {}
}
```

**Response:**
```json
{
    "id": "uuid-string",
    "status": "ok | error",
    "result": {},
    "error": "message if status is error"
}
```

**Supported methods by process:**

WiFi Manager:
- `get` — params: `{"key": "ssid|channel|connected_clients|signal_strength_dbm|status"}`
- `event` — params: `{"type": "client_joined|client_left", "mac": "xx:xx:xx:xx:xx:xx"}`

DHCP Server:
- `get` — params: `{"key": "all"}` — returns full lease table
- `allocate` — params: `{"mac": "xx:xx:xx:xx:xx:xx"}` — assigns lowest available IP
- `release` — params: `{"mac": "xx:xx:xx:xx:xx:xx"}` — frees the lease

---

## Running it

Open three terminals:

```bash
# Terminal 1
python3 dhcp_server.py

# Terminal 2
python3 wifi_manager.py

# Terminal 3 — run diagnostics or send events
python3 diagnostics_agent.py

# To simulate a client joining
python3 -c "
import socket, protocol, registry
c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
c.connect(registry.get('wifi_manager'))
c.sendall(protocol.make_request('event', {'type': 'client_joined', 'mac': 'aa:bb:cc:dd:ee:01'}).encode())
print(c.recv(1024).decode())
c.close()
"

# To release mayhem (concurrency stress test)
python3 chaos.py
```

---

## Key concepts demonstrated

- **Unix domain sockets** — same-machine IPC without network overhead
- **Request/response protocol** — structured JSON envelope with UUIDs for request tracking
- **Process-as-both-server-and-client** — WiFi manager makes outbound calls while serving inbound ones
- **Single-threaded blocking** — current limitation; concurrent requests queue via OS backlog
- **Race conditions on shared state** — `device_state` dict is vulnerable to concurrent writes (threading extension pending)
- **Service registry** — `registry.py` as a central socket path map, analogous to a service discovery system

---

## Planned extensions

- [ ] Thread-per-connection on WiFi manager with `threading.Lock()` on `device_state`
- [ ] Chaos testing to reproduce and verify fix for race conditions
- [ ] Firmware update agent process
- [ ] TR-069 management agent (cloud-to-device simulation)
- [ ] Async rewrite with `asyncio` for comparison