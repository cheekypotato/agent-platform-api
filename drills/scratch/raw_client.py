import socket
s = socket.create_connection(("example.com", 80))
s.sendall(b"GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n")
resp = b""
while chunk := s.recv(4096):
    resp += chunk
print(resp.decode(errors="replace")[:800])