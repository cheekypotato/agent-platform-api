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


while True:
    conn,_ = srv.accept()
    req = read_request(conn)
    if req is None:
        conn.close()
        continue
    print(req.method, req.path, req.query_string, req.body)
    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello")
    conn.close()