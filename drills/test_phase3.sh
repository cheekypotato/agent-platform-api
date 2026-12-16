#!/usr/bin/env bash
# Regression tests for drills/server.py: Phase 2 (2.1-2.3) + Phase 3.1
# Usage: start the server (python3 server.py), then run:  bash drills/test_phase3.sh

BASE="http://127.0.0.1:8000"
ORIGIN_OK="http://localhost:3000"
PASS=0
FAIL=0

ok()  { PASS=$((PASS+1)); printf "  PASS  %s\n" "$1"; }
bad() { FAIL=$((FAIL+1)); printf "  FAIL  %s\n        expected: %s\n        got:      %s\n" "$1" "$2" "$3"; }

# status NAME EXPECTED_CODE curl-args...   -> checks the HTTP status code
status() {
  local name=$1 want=$2; shift 2
  local got; got=$(curl -s -o /dev/null -w "%{http_code}" "$@")
  if [ "$got" = "$want" ]; then ok "$name"; else bad "$name" "$want" "$got"; fi
}

# has NAME TEXT curl-args...   -> response (headers + body) contains TEXT (case-insensitive)
has() {
  local name=$1 want=$2; shift 2
  local got; got=$(curl -si "$@")
  if printf "%s" "$got" | grep -qiF -- "$want"; then ok "$name"
  else bad "$name" "contains: $want" "$(printf "%s" "$got" | tr -d '\r' | tr '\n' ' ' | cut -c1-120)"; fi
}

# lacks NAME TEXT curl-args...   -> response does NOT contain TEXT
lacks() {
  local name=$1 unwanted=$2; shift 2
  local got; got=$(curl -si "$@")
  if printf "%s" "$got" | grep -qiF -- "$unwanted"; then bad "$name" "no: $unwanted" "found it"
  else ok "$name"; fi
}

# raw NAME EXPECTED_CODE 'raw request with \r\n'   -> sends bytes with nc, checks the status code
raw() {
  local name=$1 want=$2 req=$3
  local got; got=$(printf "$req" | nc -w 2 127.0.0.1 8000 | head -1 | awk '{print $2}')
  if [ "$got" = "$want" ]; then ok "$name"; else bad "$name" "$want" "${got:-no response}"; fi
}

# --- server must be up ---
if ! curl -s -o /dev/null "$BASE/"; then
  echo "Server not reachable at $BASE. Start it with: python3 server.py"
  exit 1
fi

echo "== Phase 2.1: parsing and responses =="
status "GET / -> 200"                          200 "$BASE/"
has    "GET / body"                            "hello from my server" "$BASE/"
has    "Connection: close header"              "Connection: close" "$BASE/"
has    "POST /echo echoes body"                '{"a":1}' -H "Content-Type: application/json" -d '{"a":1}' "$BASE/echo"
has    "POST /echo keeps Content-Type"         "Content-Type: application/json" -H "Content-Type: application/json" -d '{"a":1}' "$BASE/echo"
raw    "POST /echo without Content-Type -> 200" 200 'POST /echo HTTP/1.1\r\nContent-Length: 2\r\n\r\nhi'

echo "== Phase 2.2: 404 / 405 =="
status "GET /nope -> 404"                      404 "$BASE/nope"
status "DELETE / -> 405"                       405 -X DELETE "$BASE/"
has    "405 lists Allow: GET, OPTIONS"         "Allow: GET, OPTIONS" -X DELETE "$BASE/"
status "GET /echo -> 405"                      405 "$BASE/echo"

echo "== Phase 2.2: 400 validation =="
raw "malformed request line"                   400 'garbage\r\n\r\n'
raw "bad version"                              400 'GET / HTTP/9.9\r\n\r\n'
raw "lowercase method"                         400 'get / HTTP/1.1\r\n\r\n'
raw "target without leading /"                 400 'GET ?x=1 HTTP/1.1\r\n\r\n'
raw "header without colon"                     400 'GET / HTTP/1.1\r\nBadHeader\r\n\r\n'
raw "space before colon"                       400 'GET / HTTP/1.1\r\nHost : x\r\n\r\n'
raw "Content-Length: abc"                      400 'POST /echo HTTP/1.1\r\nContent-Length: abc\r\n\r\n'
raw "Content-Length: +5"                       400 'POST /echo HTTP/1.1\r\nContent-Length: +5\r\n\r\n'

echo "== Phase 2.3: CORS =="
PREFLIGHT=(-X OPTIONS -H "Origin: $ORIGIN_OK" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type" "$BASE/echo")
status "preflight -> 204"                      204 "${PREFLIGHT[@]}"
has    "preflight Allow-Origin"                "Access-Control-Allow-Origin: $ORIGIN_OK" "${PREFLIGHT[@]}"
has    "preflight Allow-Methods"               "Access-Control-Allow-Methods: OPTIONS, POST" "${PREFLIGHT[@]}"
has    "preflight Allow-Headers"               "Access-Control-Allow-Headers: content-type" "${PREFLIGHT[@]}"
has    "preflight Max-Age"                     "Access-Control-Max-Age" "${PREFLIGHT[@]}"
has    "allowed origin gets Allow-Origin"      "Access-Control-Allow-Origin: $ORIGIN_OK" -H "Origin: $ORIGIN_OK" "$BASE/"
has    "allowed origin gets Vary: Origin"      "Vary: Origin" -H "Origin: $ORIGIN_OK" "$BASE/"
lacks  "evil origin gets no Allow-Origin"      "Access-Control-Allow-Origin" -H "Origin: http://evil.example" "$BASE/"
has    "evil origin still gets Vary: Origin"   "Vary: Origin" -H "Origin: http://evil.example" "$BASE/"

echo "== Phase 3.1: path params =="
status "GET /users/42 -> 200"                  200 "$BASE/users/42"
has    "GET /users/42 body"                    "user 42" "$BASE/users/42"
status "GET /users -> 404"                     404 "$BASE/users"
status "GET /users/ -> 404"                    404 "$BASE/users/"
status "GET /users/42/x -> 404"                404 "$BASE/users/42/x"
status "POST /users/7 -> 405"                  405 -X POST "$BASE/users/7"
has    "405 on /users/7 lists GET, OPTIONS"    "Allow: GET, OPTIONS" -X POST "$BASE/users/7"
has    "query string doesn't affect routing"   "user 42" "$BASE/users/42?verbose=1"

echo "== Phase 3.1: query strings =="
has "simple pairs (q)"                         '"q": ["socket"]' "$BASE/search?q=socket&page=2"
has "simple pairs (page)"                      '"page": ["2"]' "$BASE/search?q=socket&page=2"
has "repeated key -> list"                     '"tag": ["a", "b"]' "$BASE/search?tag=a&tag=b"
has "+ decodes to space"                       '"q": ["hello world"]' "$BASE/search?q=hello+world"
has "%26 decodes to &"                         '"q": ["a&b"]' "$BASE/search?q=a%26b"
has "key without value kept"                   '"debug": [""]' "$BASE/search?debug"
has "no query -> {}"                           "{}" "$BASE/search"

echo "== Still alive =="
status "GET / after all tests -> 200"          200 "$BASE/"

echo
echo "Passed: $PASS   Failed: $FAIL"
[ "$FAIL" -eq 0 ]
