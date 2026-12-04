import socket

def read_response(socket,buff):
    # read until the headers
    while b"\r\n\r\n" not in buff:
        chunk = socket.recv(4096)
        buff += chunk
    header, buff = buff.split(b"\r\n\r\n", 1)

    # decode and store the headers
    lines = header.decode('iso-8859-1').split('\r\n')
    status = lines[0]
    headers={}
    for line in lines[1:]:
        key, value = line.split(":",1)
        headers[key.strip().lower()] = value.strip()
    # print("STATUS:", status)
    for k, v in headers.items():
         print(f"  {k}: {v}")
    
    # get the value of content-length
    n = int(headers.get('content-length',0))

    # read n bytes from the body  
    while len(buff)<n:
        chunk = socket.recv(4096)
        buff += chunk
    body, leftover = buff[:n], buff[n:] # leftover = start of the NEXT response, if any
    return status, headers, body, leftover

s = socket.create_connection(('httpbin.org', 80))
req = b'GET / HTTP/1.1\r\nHost:httpbin.org\r\n\r\n' # notice no 'Connection: close' in request
resp = b''
for i in range (2):
    s.sendall(req)
    status, headers, body, leftover = read_response(s,resp)
    print(i, status, '| body bytes:',len(body))
s.close()