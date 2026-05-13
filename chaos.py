import socket
import registry
import protocol
import time
import random
import threading

def device_connect(mac):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(registry.get("wifi_manager"))
    
    request = protocol.make_request("event", {"mac": mac})
    client.sendall(request.encode())
    
    raw = client.recv(1024)
    
    client.close()

    return protocol.parse(raw.decode())

MACS = [
    "aa:bb:cc:dd:ee:01",
    "aa:bb:cc:dd:ee:02",
    "aa:bb:cc:dd:ee:03",
    "aa:bb:cc:dd:ee:04",
    "aa:bb:cc:dd:ee:05",
]

def send_request(request, label):
    try:
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        client.connect(registry.get("wifi_manager"))
        client.sendall(request.encode())
        raw = client.recv(1024)
        result = protocol.parse(raw.decode())
        print(f"[{label}] {result}")
        client.close()
    except Exception as e:
        print(f"[{label}] FAILED: {e}")

def spam_diagnostics(thread_id):
    for _ in range(5):
        req = protocol.make_request("get", {"key": "connected_clients"})
        send_request(req, f"diag-{thread_id}")
        time.sleep(random.uniform(0, 0.05))

def spam_joins(thread_id):
    for mac in MACS:
        req = protocol.make_request("event", {
            "type": "client_joined",
            "mac": mac
        })
        send_request(req, f"join-{thread_id}")
        time.sleep(random.uniform(0, 0.05))

def spam_leaves(thread_id):
    for mac in MACS:
        req = protocol.make_request("event", {
            "type": "client_left",
            "mac": mac
        })
        send_request(req, f"leave-{thread_id}")
        time.sleep(random.uniform(0, 0.05))

threads = []

# 5 diagnostics agents all querying simultaneously
for i in range(5):
    t = threading.Thread(target=spam_diagnostics, args=(i,))
    threads.append(t)

# 3 threads hammering client_joined events
for i in range(3):
    t = threading.Thread(target=spam_joins, args=(i,))
    threads.append(t)

# 2 threads hammering client_left events
for i in range(2):
    t = threading.Thread(target=spam_leaves, args=(i,))
    threads.append(t)

print(f"Launching {len(threads)} threads simultaneously...\n")

# Start all threads at the same moment
for t in threads:
    t.start()

for t in threads:
    t.join()

print("\nChaos complete.")