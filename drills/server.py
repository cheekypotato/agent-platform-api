import socket, traceback, re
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

class BadRequest(Exception):    #Defining our own exception object
    """The client sent something that isn't valid HTTP -> 400."""
    pass

def read_request(conn):     # similar to keep-alive client  #to parse the request from the client 
    buf = b""
    while b"\r\n\r\n" not in buf:   #read till the headers
        chunk = conn.recv(4096)
        if not chunk:
            return None
        buf += chunk

    head, rest = buf.split(b"\r\n\r\n",1)
    lines = head.decode('iso-8859-1').split("\r\n")     
    parts = lines[0].split(" ")
    if len(parts) != 3:
        raise BadRequest(f"malformed request line: {lines[0]!r}")   #Raising the error if status line doesn't split into 3 parts.
    method, target, version = parts       #extract info from status
    if not (method.isalpha() and method.isupper()):
        raise BadRequest(f'Invalid method: {method!r}')
    if version not in ('HTTP/1.0','HTTP/1.1'):
        raise BadRequest(f'HTTP version not supported : {version!r}')
    path, _, query_string = target.partition("?")
    if path[0] != '/':
        raise BadRequest(f'Invalid Path: {path!r}')

    headers={}      #store headers
    for line in lines[1:]:
        if ':' not in line:
            raise BadRequest(f"Invalid header line: {line!r}")
        key, value = line.split(':',1)
        if key.endswith(" "):
            raise BadRequest(f"Found whitespace before colon: {key}:")
        headers[key.strip().lower()] = value.strip()
        
    raw = (headers.get('content-length','0'))
    if not re.fullmatch(r"[0-9]+", raw):    #cheking if content-length is combination of only characters 0–9, i.e. non-neg int
        raise BadRequest(f"Content-Length must be a non-negative integer: {raw!r}")
    n = int(raw)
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
    headers['Connection'] = 'close'
    headers_compile=""
    for key, value in headers.items():
        headers_compile += f'{key}: {value}\r\n'
    head = (status_line+headers_compile+"\r\n").encode("iso-8859-1")
    conn.sendall(head + body)

############ implementing routing
def home(req):
    return 200, b"hello from my server\n", {"Content-Type": "text/plain"}

def echo(req):
    return 200, req.body, {"Content-Type":req.headers.get("content-type", "application/octet-stream")}

ROUTES = {
    "/":     {"GET": home},
    "/echo": {"POST": echo},
}

ALLOWED_ORIGINS = {"http://localhost:3000"}

def cors_headers(req):
    origin = req.headers.get("origin")
    if origin in ALLOWED_ORIGINS:
        return {"Access-Control-Allow-Origin": origin, "Vary": "Origin"}
    return {"Vary": "Origin"}

def handle(req):    # assigns status code, body and headers basede on the request 
    allowed = list(ROUTES[req.path]) + ["OPTIONS"]
    if req.path not in ROUTES:
        return 404, b"Unknown path", {"Content-Type": "text/plain"}
    elif (req.method == 'OPTIONS'):     # tackle if any request has OPTIONS method on any path
        origin = req.headers.get("origin")
        if origin in ALLOWED_ORIGINS:
            return 204, b"", {"Access-Control-Allow-Origin": origin, "Vary": "Origin",
            "Access-Control-Allow-Methods": ", ".join(allowed),
            "Access-Control-Allow-Headers": req.headers.get("access-control-request-headers", ""),
            "Access-Control-Max-Age": "600",}
        else: return 204, b"", {}
    elif (req.method not in ROUTES[req.path].keys()):
        return 405, b"Method not allowed", {'Allow': ','.join(allowed)}
    else:
        return (ROUTES[req.path])[req.method](req)
    

while True:
    conn, addr = srv.accept()
    try:    #use error handling so the server is not down on a bad request
        req = read_request(conn)
        if req is None:
            continue
        status, body, headers = handle(req)
        headers = {**headers,**cors_headers(req)}
        send_response(conn, status, body, headers)
        print(f'{addr[0]} "{req.method} {req.path} {req.version}" {status} {len(body)}')
    except BadRequest as e:     #Catching the specific error that we raised, prior to the general errors that are caught in Exception 
        send_response(conn, 400, f"bad request: {e}\n".encode(), {"Content-Type": "text/plain"})    
    except Exception as e:
        traceback.print_exc()
        #print("handler error:", repr(e))
        send_response(conn, 500, b"internal server error\n", {"Content-Type": "text/plain"})
    finally:
        conn.close()
