SERVICES = {
    "wifi_manager": "/tmp/wifi_manager.sock",
    "dhcp_server":  "/tmp/dhcp_server.sock",
    "diagnostics":  "/tmp/diagnostics.sock",
}

def get(service_name):
    return SERVICES[service_name]