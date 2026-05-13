from datetime import datetime
import socket
import os
import json
import protocol
import registry
import threading

if os.path.exists(registry.get("dhcp_server")):
    os.remove(registry.get("dhcp_server"))

server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(registry.get("dhcp_server"))
server.listen(5)

print("DHCP Server running, waiting for requests...")

IP_POOL_START = 100
IP_POOL_END = 109
IP_PREFIX = "192.168.1."

# leases = {
#     "aa:bb:cc:dd:ee:ff": {
#         "ip": "192.168.1.103",
#         "assigned_at": datetime.now(),
#         "permanent": False
#     }, ...
# }
leases = {}

def get_lowest_ip():
    used_ips = {lease["ip"] for lease in leases.values()}
    for i in range(IP_POOL_START, IP_POOL_END + 1):
        ip = f"{IP_PREFIX}{i}"
        if ip not in used_ips:
            return ip
    return None

def handle_connection(conn):
    data = conn.recv(1024).decode()
    try:
        msg = protocol.parse(data)
        method = msg["method"]
        params = msg["params"]
        request_id = msg["id"]

        if method == "get":
            key = params["key"]
            if key == "all":
                result = leases
                response = protocol.make_response(request_id, result=result)
                conn.sendall(response.encode())
            else:
                error = f"unknown key: {key}"
                response = protocol.make_response(request_id, error=error)
                conn.sendall(response.encode())
        
        elif method == "allocate":
            mac_address = params["mac"]
            ip_address = get_lowest_ip()
            if not ip_address:
                error = f"no ip addresses available"
                response = protocol.make_response(request_id, error=error)
                conn.sendall(response.encode())
            lease = {
                "ip": ip_address,
                "assigned_at": datetime.now(),
                "permanent": False
            }
            leases[mac_address] = lease
            result = lease
            response = protocol.make_response(request_id, result=result)
            conn.sendall(response.encode())
        elif method == "release":
            mac_address = params["mac"]
            if mac_address in leases:
                del leases[mac_address]
                result = {"value": mac_address}
                response = protocol.make_response(request_id, result=result)
                conn.sendall(response.encode())
            else:   
                error = f"unknown mac address: {mac_address}"
                response = protocol.make_response(request_id, error=error)
                conn.sendall(response.encode())
        else:
            response = protocol.make_response(request_id, error=f"unknown method: {method}")
            conn.sendall(response.encode())

    except json.JSONDecodeError:
        conn.sendall(b'{"status":"error","error":"invalid JSON"}')
    except KeyError as e:
        conn.sendall(b'{"status":"error","error":"malformed envelope"}')
    finally:
        conn.close()

while True:
    conn, _ = server.accept()
    thread = threading.Thread(target=handle_connection, args=(conn,))
    thread.daemon = True
    thread.start()