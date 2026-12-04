import socket
from dataclasses import dataclass
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(('127.0.0.1', 8000)) ; srv.listen()
print("listening on 127.0.0.1:8000")

@dataclass
class Request:      #create Request class for storing values
    method : str
    path : str
    query_string : str
    version : str
    headers : dict
    body : bytes = b''

def read_request(conn):     # similar to keep-alive client
    buf = b""
    while b"\r\n\r\n" not in buf:   #read till the headers
        chunk = conn.recv(4096)
        if not chunk:
            return None
        buf += chunk

    head, rest = buf.split(b"\r\n\r\n",1)
    lines = head.decode('iso-8859-1').split("\r\n")     
    method, target, version = lines[0].split(" ")       #extract info from status
    path, _, query_string = target.partition("?")

    headers={}      #store headers
    for line in lines[1:]:
        key, value = line.split(':',1)
        headers[key.strip().lower()] = value.strip()
        
    
    n = int(headers.get('content-length',0))
    while len(rest) < n:
        chunk = conn.recv(4096)
        if not chunk:
            return None
        rest += chunk

    body = rest[:n]
    return Request(method, path, query_string, version, headers, body)

REASONS = {200: "OK", 201: "Created", 204: "No Content", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed", 
           500: "Internal Server Error"}
def send_response(conn, status, body: bytes, headers: dict):  #sends response based on the status codes
    status_line = f"HTTP/1.1 {status} {REASONS[status]}\r\n"
    for k in list(headers):
        if k.lower() == "content-length":               # the server alone owns Content-Length
            del headers[k]
    headers["content-length"] = str(len(body))
    headers_compile=""
    for key, value in headers.items():
        headers_compile += f'{key}: {value}\r\n'
    head = (status_line+headers_compile+"\r\n").encode("iso-8859-1")
    conn.sendall(head + body)

def handle(req):
    if req.path == "/" and req.method == "GET":
        return 200, b"hello from my server\n", {"Content-Type": "text/plain"}
    if req.path == "/echo" and req.method == "POST":
        return 200, req.body, {"Content-Type":req.headers.get("content-type", "application/octet-stream")}   # return the request body back, with the request's own Content-Type
    return 404, b"not found\n", {"Content-Type": "text/plain"}


while True:
    conn, addr = srv.accept()
    try:
        req = read_request(conn)
        if req is None:
            continue
        status, body, headers = handle(req)
        send_response(conn, status, body, headers)
    except Exception as e:
        print("handler error:", repr(e))
        send_response(conn, 500, b"internal server error\n", {"Content-Type": "text/plain"})
    finally:
        conn.close()