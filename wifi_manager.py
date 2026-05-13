import socket
import os
import json
import protocol
import registry

# Clean up old socket file if it exists
if os.path.exists(registry.get("wifi_manager")):
    os.remove(registry.get("wifi_manager"))

server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(registry.get("wifi_manager"))
server.listen(5)

print("WiFi Manager running, waiting for requests...")

# Simulated device state (this would come from the HAL in real RDK-B)
device_state = {
    "ssid": "Xfinity-Home-5G",
    "channel": 36,
    "connected_clients": {},
    "signal_strength_dbm": -65,
    "status": "up"
}

def get_ip_lease(mac):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(registry.get("dhcp_server"))

    request = protocol.make_request("allocate", {"mac": mac})
    client.sendall(request.encode())

    raw = client.recv(1024)
    client.close()

    return protocol.parse(raw.decode())

def release_ip_lease(mac):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(registry.get("dhcp_server"))

    request = protocol.make_request("release", {"mac": mac})
    client.sendall(request.encode())

    raw = client.recv(1024)
    client.close()

    return protocol.parse(raw.decode())

while True:
    conn, _ = server.accept()
    data = conn.recv(1024).decode()
    
    try:
        msg = protocol.parse(data)
        method = msg["method"]
        params = msg["params"]
        request_id = msg["id"]

        if method == "get":
            key = params["key"]
            if key in device_state:
                result = {"value": device_state[key]}
                response = protocol.make_response(request_id, result=result)
                conn.sendall(response.encode())
            else:
                error = f"unknown device state: {key}"
                reponse = protocol.make_response(request_id, error=error)
                conn.sendall(response.encode())
        elif method == "event":
            event_type = params["type"]
            if event_type == "client_joined":
                mac = params["mac"]
                lease = get_ip_lease(mac)
                device_state["connected_clients"][mac] = lease
                print(f"Client {mac} joined with IP {lease['ip']}")
                response = protocol.make_response(request_id, result=lease)
                conn.sendall(response.encode())
            elif event_type == "client_left":
                mac = params["mac"]
                response = release_ip_lease(mac)
                if mac in device_state["connected_clients"]:
                    del device_state["connected_clients"][mac]
                    print(f"Client {mac} left")
                conn.sendall(response.encode())
            else:
                error = f"unknown event type: {event_type}"
                response = protocol.make_response(request_id, error=error)
                conn.sendall(response.encode())
        else:
            error = f"unknown method: {method}"
            response = protocol.make_response(request_id, error=error)
            conn.sendall(response.encode())

    except json.JSONDecodeError:
        conn.sendall(b'{"status":"error","error":"invalid JSON"}')
    except KeyError as e:
        conn.sendall(b'{"status":"error","error":"malformed envelope"}')
    finally:
        conn.close()