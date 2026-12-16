# --- 2.1: basics ---
curl -i http://127.0.0.1:8000/                                    # 200, "hello from my server", Connection: close
curl -i -H "Content-Type: application/json" -d '{"a":1}' http://127.0.0.1:8000/echo   # 200, body {"a":1}, application/json
printf "POST /echo HTTP/1.1\r\nContent-Length: 2\r\n\r\nhi" | nc 127.0.0.1 8000       # 200, application/octet-stream

# --- 2.2: 404 / 405 ---
curl -i http://127.0.0.1:8000/nope                                # 404
curl -i -X DELETE http://127.0.0.1:8000/                          # 405, Allow: GET, OPTIONS
curl -i http://127.0.0.1:8000/echo                                # 405, Allow: OPTIONS, POST

# --- 2.2: 400 validation ---
printf "garbage\r\n\r\n" | nc 127.0.0.1 8000                                          # 400 malformed request line
printf "GET / HTTP/9.9\r\n\r\n" | nc 127.0.0.1 8000                                   # 400 version
printf "get / HTTP/1.1\r\n\r\n" | nc 127.0.0.1 8000                                   # 400 method
printf "GET ?x=1 HTTP/1.1\r\n\r\n" | nc 127.0.0.1 8000                                # 400 target
printf "GET / HTTP/1.1\r\nBadHeader\r\n\r\n" | nc 127.0.0.1 8000                      # 400 no colon
printf "GET / HTTP/1.1\r\nHost : x\r\n\r\n" | nc 127.0.0.1 8000                       # 400 space before colon
printf "POST /echo HTTP/1.1\r\nContent-Length: abc\r\n\r\n" | nc 127.0.0.1 8000      # 400 Content-Length
printf "POST /echo HTTP/1.1\r\nContent-Length: +5\r\n\r\n" | nc 127.0.0.1 8000       # 400 Content-Length

# --- 2.3: CORS ---
curl -i -X OPTIONS http://127.0.0.1:8000/echo \
  -H "Origin: http://localhost:3000" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type"               # 204, Allow-Origin: http://localhost:3000, Allow-Methods, Max-Age, Vary
curl -i -H "Origin: http://localhost:3000" http://127.0.0.1:8000/   # 200, Allow-Origin: http://localhost:3000, Vary: Origin
curl -i -H "Origin: http://evil.example" http://127.0.0.1:8000/     # 200, NO Allow-Origin, Vary: Origin

# --- still alive after all of the above ---
curl -i http://127.0.0.1:8000/                                    # 200