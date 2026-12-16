import socket, traceback, re
from dataclasses import dataclass
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(('127.0.0.1', 8000)) ; srv.listen()
print("listening on 127.0.0.1:8000")
from urllib.parse import parse_qs
import json

@dataclass
class Request:      #create Request class for storing values
    method : str
    path : str
    query_string : str
    query: dict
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
    if not target.startswith("/"):
        raise BadRequest(f"Invalid target: {target!r}")
    path, _, query_string = target.partition("?")
    query = parse_qs(query_string, keep_blank_values= True)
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
    return Request(method, path, query_string, query,  version, headers, body)  #Pass values strictly in the same order as when defining the dataclass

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



ALLOWED_ORIGINS = {"http://localhost:3000"}

def cors_headers(req: Request):
    origin = req.headers.get("origin")
    if origin in ALLOWED_ORIGINS:
        return {"Access-Control-Allow-Origin": origin, "Vary": "Origin"}
    return {"Vary": "Origin"}

# ROUTES = {
#     "/":     {"GET": home},
#     "/echo": {"POST": echo},
# }
# def handle(req: Request):    # assigns status code, body and headers basede on the request 
#     allowed = list(ROUTES[req.path]) + ["OPTIONS"]
#     if req.path not in ROUTES:
#         return 404, b"Unknown path", {"Content-Type": "text/plain"}
#     elif (req.method == 'OPTIONS'):     # tackle if any request has OPTIONS method on any path
#         origin = req.headers.get("origin")
#         if origin in ALLOWED_ORIGINS:
#             return 204, b"", {"Access-Control-Allow-Origin": origin, "Vary": "Origin",
#             "Access-Control-Allow-Methods": ", ".join(allowed),
#             "Access-Control-Allow-Headers": req.headers.get("access-control-request-headers", ""),
#             "Access-Control-Max-Age": "600",}
#         else: return 204, b"", {}
#     elif (req.method not in ROUTES[req.path].keys()):
#         return 405, b"Method not allowed", {'Allow': ','.join(allowed)}
#     else:
#         return (ROUTES[req.path])[req.method](req)

ROUTES = []                      # replaces the dict

def route(method, pattern):
    def register(fn):
        ROUTES.append((method, pattern, fn))
        return fn
    return register

@route("GET", "/")
def home(req, params): return 200, b"hello from my server\n", {"Content-Type": "text/plain"}

@route("POST", "/echo")
def echo(req, params): return 200, req.body, {"Content-Type":req.headers.get("content-type", "application/octet-stream")}

@route("GET", "/users/{id}")
def get_user(req, params):
    return 200, f"user {params['id']}\n".encode(), {"Content-Type": "text/plain"}

@route("GET", "/search")
def search(req, params): return 200, json.dumps(req.query).encode(), {"Content-Type": "application/json"}

def match(path, pattern):
    params = {}
    path_seg, pattern_seg = path.split("/"), pattern.split("/")
    if len(path_seg) != len(pattern_seg):
        return None
    for u,v in  zip(path_seg, pattern_seg):
        if (v.startswith('{') and v.endswith('}')):
            if u == "" : return None    # so that /users/ doesnt make params['id'] = ""
            params[v[1:-1]] = u # v[1:-1] to strip away the braces from v. key should be 'id', not {'id'} 
        elif not u == v:
            return None
    return params
########## unit testing
# testing only the function so that any later error can be isolated easily.
assert match("/users/42", "/users/{id}") == {"id": "42"}
assert match("/users/42/notes/7", "/users/{uid}/notes/{nid}") == {"uid": "42", "nid": "7"}
assert match("/", "/") == {}
assert match("/users", "/users/{id}") is None
assert match("/posts/42", "/users/{id}") is None
assert match("/users/", "/users/{id}") is None
assert match("/nope", "/") is None
print("match OK")


def handle(req):
    # 1. every route whose pattern matches this path (exact for now)
    matches = [(m, fn, params) for (m, p, fn) in ROUTES if (params := match(req.path, p)) is not None]      # := Walrus operator. It assigns and tests in one expression.
    if not matches:
        return 404, b"Unknown path\n", {"Content-Type": "text/plain"}

    allowed = sorted({m for m, _, _ in matches} | {"OPTIONS"})

    # 2. preflight, using your existing OPTIONS logic and `allowed`
    if req.method == "OPTIONS":
        origin = req.headers.get("origin")
        if origin in ALLOWED_ORIGINS:
            return 204, b"", {"Access-Control-Allow-Origin": origin, "Vary": "Origin",
            "Access-Control-Allow-Methods": ", ".join(allowed),
            "Access-Control-Allow-Headers": req.headers.get("access-control-request-headers", ""),
            "Access-Control-Max-Age": "600",}
        else: return 204, b"", {}

    # 3. find the handler for this method
    for m, fn, params in matches:
        if m == req.method:
            return fn(req, params)          # params is empty until Step 2
    return 405, b"Method not allowed\n", {"Allow": ", ".join(allowed), "Content-Type": "text/plain"}

while True:
    conn, addr = srv.accept()
    req, status = None, None
    try:    #use error handling so the server is not down on a bad request
        req = read_request(conn)
        if req is None:
            print("request = None")
            continue
        status, body, headers = handle(req)
        headers = {**headers,**cors_headers(req)}
        send_response(conn, status, body, headers)
    except BadRequest as e:     #Catching the specific error that we raised, prior to the general errors that are caught in Exception 
        status = 400
        send_response(conn, 400, f"bad request: {e}\n".encode(), {"Content-Type": "text/plain"})    
    except Exception as e:
        status = 500
        traceback.print_exc()
        #print("handler error:", repr(e))
        send_response(conn, 500, b"internal server error\n", {"Content-Type": "text/plain"})
    finally:
        conn.close()
        if status is not None:
            line = f"{req.method} {req.path} {req.version}" if req else "-"
            print(f'{addr[0]} "{line}" {status}')