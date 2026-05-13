# Session Log — gateway-sim
## Date: May 13, 2026

---

## Context

Day 1 of internship prep for a Systems Architecture internship at Comcast on the TPX CPE and RDK team.
Goal: go from Linux-naive and Python-comfortable to genuinely useful on day one.
This session focused on understanding what the gateway actually is, how RDK-B works, and building a working IPC simulation from scratch.

---

## What was built

Three communicating processes over Unix domain sockets, simulating the IPC architecture of an RDK-B gateway:

- `wifi_manager.py` — server that maintains WiFi device state and handles client join/leave events; also acts as a client to the DHCP server
- `dhcp_server.py` — server that manages a pool of 10 IP leases (192.168.1.100–109), allocating and releasing on request
- `diagnostics_agent.py` — client that queries both servers and produces a unified status report
- `protocol.py` — shared JSON envelope library with UUID-based request tracking
- `registry.py` — central service registry mapping process names to socket paths
- `chaos.py` — concurrency stress tester spawning 10 simultaneous threads

---

## Notes

### Unix sockets vs TCP
The `.sock` file is an address (a rendezvous point), not a data channel. Data never touches disk — the kernel copies bytes directly between process memory spaces. This is why Unix sockets are microseconds fast vs milliseconds for TCP. HTTP is for cross-machine communication; Unix sockets are for same-machine IPC. This is the core reason RDK-B uses RBUS (Unix sockets) rather than HTTP between its processes.

### The listen(5) backlog — corrected misconception
Initial assumption: the OS drops the second connection if two clients connect simultaneously.
Correct behavior: the OS queues up to 5 pending connections (the backlog argument). The second client connects successfully and waits. It only fails if the queue is full or times out. This is why the single-threaded server mostly works in light testing — the backlog absorbs bursts.

### Why blocking matters on constrained hardware
On a laptop, a blocked accept() resolves in microseconds. On a 1GHz ARM chip with 512MB RAM (the actual gateway hardware), blocking delays compound. If the WiFi manager is handling a client_joined event (which requires an outbound call to the DHCP server), it can't accept new connections until that full round trip completes. Under load, this cascades: diagnostics get stale data, events queue up, latency spikes.

### The dual-role problem
The WiFi manager is both a server (accepting inbound requests) and a client (calling the DHCP server on client_joined/client_left events). While it's blocked waiting for the DHCP server response, the entire WiFi manager is unavailable. This is the concrete motivation for threading.

### Race conditions on shared state
`device_state` is a Python dict shared across the main thread. Once threading is added, two threads simultaneously writing `connected_clients` can corrupt the dict — a thread can delete a key right between another thread's existence check and read. The fix is `threading.Lock()` wrapping all reads and writes to shared state. This critical section pattern is the fundamental primitive for concurrent state management.

### Distinction between request-response and fire-and-forget
Some processes requests do not need a response. This is called fire-and-forget. One such example is when the wifi manager receives a `client_joined` event. It simply has the update the device_state without a response since no other modules are dependent on that update.

### Importance of protocol
`wifi_manager.py` and the `dchp_server.py` initially received different types of requests with different structures. This made unpacking these values difficult, inconsistent, and unintuitive. To make this cleaner and more structured, `protocol.py` was used to standardize the format of all requests and responses. In addition, uuids were included to facilitate request tracking.


---

## Design decisions made

### Registry pattern (`registry.py`)
Rather than hardcoding `/tmp/wifi_manager.sock` everywhere, all socket paths live in a central dict. Any process imports `registry.get("wifi_manager")` to find the address. This mirrors service discovery in real distributed systems and makes the socket paths trivially changeable without hunting through all files. There is still more to be done here, this pattern breaks with in increased volume of dynamic processes which can result in the registry getting out of sync. 

### Unified event method with typed subtypes
Events use `"method": "event"` with `"type": "client_joined|client_left"` nested in params, rather than making each event a top-level method. This routes all event traffic through one handler branch and distinguishes subtypes inside params — cleaner than proliferating top-level methods. Mirrors the RBUS event subscription model.

### `connected_clients` as a dict (mac → lease), not a count
Original design had `connected_clients` as an integer. Changed to a dict keyed by MAC address storing the full DHCP lease. This makes the state richer (you can look up any client's IP from the WiFi manager without querying DHCP), at the cost of more complex state management. Worth it because it reflects how real gateway state actually works.

### DHCP server stays single-threaded (for now)
The WiFi manager needs threading because it's heavily shared and makes blocking outbound calls. The DHCP server handles simple, fast operations (dict lookup and write) with infrequent requests. The OS backlog absorbs the rare simultaneous requests without measurable delay. Threading adds lock complexity without meaningful benefit at current scale. Will revisit if chaos testing reveals problems.

### `datetime.now()` stored as object, not string
DHCP leases store `assigned_at` as a Python datetime object. This causes serialization issues when the full lease table is returned via JSON (datetime is not JSON-serializable by default). Known issue — fix is `datetime.now().isoformat()` on storage. Left as a known bug for now.

### Pool exhaustion
With a small toy pool of 10 IP addresses, pool exhaustion is inevitable running stress tests. To solve this, lease expiry was incorporated by marking this explicitly as a `permanent: False` field in the devices lease. 

---

## What's not done yet (next session)

- [ ] `threading.Lock()` wrapping all `device_state` mutations
- [ ] Reproduce race condition deliberately with chaos.py before adding the lock
- [ ] Fix datetime serialization bug in DHCP leases
- [ ] Error handling: what happens when DHCP server is down and WiFi manager tries to call it?
- [ ] Timeout on outbound socket calls (currently blocks forever if server doesn't respond)

---

## Connection to real RDK-B

| This simulation | Real RDK-B equivalent |
|---|---|
| Unix socket per process | RBUS point-to-point connections |
| `registry.py` socket map | RBUS service registration |
| JSON envelope with method/id/params | RBUS message format |
| `device_state` dict | TR-181 data model parameter tree |
| WiFi manager calling DHCP server | CCSP component cross-calls |
| Diagnostics agent sweeping all processes | TR-069 agent reading device state for Comcast cloud |
| `listen(5)` backlog | RBUS connection queue |
| Threading + Lock | Mutex protection on shared CCSP component state |