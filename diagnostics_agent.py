import socket
import time
import protocol
import registry

def get_wifi_param(param):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(registry.get("wifi_manager"))
    
    request = protocol.make_request("get", {"key": param})
    client.sendall(request.encode())
    
    raw = client.recv(1024)
    
    client.close()

    return protocol.parse(raw.decode())

def get_leases():
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(registry.get("dhcp_server"))
    
    request = protocol.make_request("get", {"key": "all"})
    client.sendall(request.encode())
    
    raw = client.recv(1024)
    
    client.close()

    return protocol.parse(raw.decode())

# Simulate a diagnostics sweep -- what a TR-069 agent might do
params_to_check = ["ssid", "channel", "connected_clients", "signal_strength_dbm", "status"]

print("\nRunning diagnostics sweep...\n")

print("WIFI MANAGER")
print("-" * 40)

for param in params_to_check:
    result = get_wifi_param(param)
    if result["status"] == "ok":
        print(f"{param:25} {result['result']['value']}")
    else:
        print(f"{param:25} ERROR: {result['error']}")
    time.sleep(0.1)

print("-" * 40)

print("DHCP SERVER")
print("-" * 40)

result = get_leases()
if result["status"] == "ok":
    leases = result["result"]
    if leases:
        # Print header
        print(f"{'MAC ADDRESS':<20} {'IP ADDRESS':<15} {'ASSIGNED AT':<20} {'PERMANENT':<10}")
        print("-" * 40)
        for mac, info in leases.items():
            ip = info.get("ip", "")
            assigned_at = info.get("assigned_at", "")
            permanent = info.get("permanent", False)
            print(f"{mac:<20} {ip:<15} {assigned_at:<20} {str(permanent):<10}")
    else:
        print("[no DHCP leases assigned]")
else:
    print(f"ERROR: {result['error']}")

print("-" * 40)

print("Diagnostics complete.\n")