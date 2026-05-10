import network
import socket
import os
from time import sleep

# ===== CONFIG =====

WEB_ROOT = "www"

# ===== LOAD WIFI CONFIG =====

CONFIG_FILE = "config/net_config.txt"


def load_wifi_config():
    ssid = None
    password = None

    try:
        with open(CONFIG_FILE, "r") as file:
            for line in file:
                line = line.strip()

                if line.startswith("SSID:"):
                    ssid = line.split(":", 1)[1].strip()

                elif line.startswith("Password:"):
                    password = line.split(":", 1)[1].strip()

    except Exception as e:
        raise Exception("Cannot read WiFi config: {}".format(e))

    if not ssid or not password:
        raise Exception("SSID or Password missing in config")

    return ssid, password


SSID, PASSWORD = load_wifi_config()

# ===== CONNECT TO WIFI =====

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(SSID, PASSWORD)

print("Connecting to WiFi...")

while not wlan.isconnected():
    sleep(1)

ip = wlan.ifconfig()[0]

print("Connected!")
print("IP:", ip)

# ===== START SERVER =====

addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(addr)
server.listen(5)

print("Listening on", addr)
print("Open: http://{}/".format(ip))

# ===== HELPERS =====

def get_content_type(path):
    if path.endswith(".html"):
        return "text/html"

    elif path.endswith(".css"):
        return "text/css"

    elif path.endswith(".js"):
        return "application/javascript"

    elif path.endswith(".json"):
        return "application/json"

    elif path.endswith(".png"):
        return "image/png"

    elif path.endswith(".jpg") or path.endswith(".jpeg"):
        return "image/jpeg"

    elif path.endswith(".txt"):
        return "text/plain"

    return "application/octet-stream"


def safe_path(path):
    """
    Validate requested path and return safe local file path.
    """

    # remove query params
    path = path.split("?")[0]

    # default page
    if path == "/":
        path = "/index.html"

    # block traversal attacks
    if ".." in path:
        return None

    # build local path
    local_path = WEB_ROOT + path

    # normalize slashes
    local_path = local_path.replace("//", "/")

    # ensure file exists
    try:
        stat = os.stat(local_path)

        # block directories
        # MicroPython: directory flag check
        if stat[0] & 0x4000:
            return None

    except:
        return None

    return local_path


def build_response(status, content_type, body):
    return (
        "HTTP/1.1 {}\r\n"
        "Content-Type: {}\r\n"
        "Content-Length: {}\r\n"
        "Connection: close\r\n"
        "\r\n"
        "{}"
    ).format(status, content_type, len(body), body)


# ===== MAIN LOOP =====

while True:
    try:
        client, client_addr = server.accept()

        print("Client connected:", client_addr)

        request = client.recv(1024).decode()

        if not request:
            client.close()
            continue

        print("Request:\n", request)

        # first request line
        request_line = request.split("\n")[0]

        print("Request line:", request_line)

        parts = request_line.split(" ")

        # validate HTTP request
        if len(parts) < 2:
            response = build_response(
                "400 Bad Request",
                "text/plain",
                "400 Bad Request"
            )

            client.send(response)
            client.close()
            continue

        method = parts[0]
        path = parts[1]

        print("Method:", method)
        print("Path:", path)

        # only GET supported
        if method != "GET":
            response = build_response(
                "405 Method Not Allowed",
                "text/plain",
                "Only GET supported"
            )

            client.send(response)
            client.close()
            continue

        # validate path
        file_path = safe_path(path)

        if file_path is None:
            response = build_response(
                "404 Not Found",
                "text/plain",
                "404 Not Found"
            )

        else:
            # read file
            with open(file_path, "r") as file:
                data = file.read()

            content_type = get_content_type(file_path)

            response = build_response(
                "200 OK",
                content_type,
                data
            )

        client.send(response)

    except Exception as e:
        print("Error:", e)

    finally:
        client.close()
