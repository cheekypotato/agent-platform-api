Phase 1.1
 Break it:
    Remove Host. Explain: why does HTTP/1.1 require it? (Many sites share one IP.)
    How a keep-alive client knows a response is finished, using Content-Length.
    Why that fails when a body is chunked, and how chunked encoding marks its own end with hex sizes and a 0 chunk.
    Remove Connection: close. Explain: why does the loop hang? (Keep-alive.)
    Drop the final \r\n. Explain: how does a server know where headers end?

---

## Insights log (maintained by Claude)
Format: **Problem → Fix → Why it matters.** Your own Explain answers stay above this line.

### Phase 1: HTTP by hand
| Problem | Fix | Why it matters |
| --- | --- | --- |
| TCP is a byte stream with no message boundaries | HTTP frames itself: a blank line (`\r\n\r\n`) ends the headers; `Content-Length` or chunked encoding ends the body | Every HTTP parser, client or server, is built on these two rules |
| Client loop hung without `Connection: close` | Read headers, then exactly `Content-Length` body bytes; keep leftover bytes for the next response | `recv` returns `b""` only when the peer closes; keep-alive needs length-based framing |
| example.com gave `body bytes: 0` | It sent `Transfer-Encoding: chunked` (hex size lines, ending with a `0` chunk) | Servers that don't know the size up front stream chunks instead |
| `recv(4096)` returned fewer bytes | `n` is only an upper limit; always loop | Never assume one `recv` gives one message |
| `(304)` in the curl TLS trace | It's the TLS 1.3 version (0x0304), not HTTP 304 | ALPN in the TLS handshake picks HTTP/2 vs HTTP/1.1 |
| HTTP/2 vs HTTP/1.1 output looked different | Same meaning, different wire format: pseudo-headers, no reason phrase, lowercase names | Header names are case-insensitive, so always normalize them |

### Phase 2: Raw server
| Problem | Fix | Why it matters |
| --- | --- | --- |
| `Address already in use` on restart | `SO_REUSEADDR` before `bind()` | Old connections sit in TIME_WAIT for 30-60 s |
| curl: `Couldn't connect` | The server must be running in its own terminal | `accept()` blocking looks like a freeze but means "waiting for a client" |
| Server hung or spun at 100% CPU | Every `recv` loop must keep what it read and stop on `b""` | Most networking hangs break one of those two rules |
| `TypeError` splitting bytes with a str | Use `b"\r\n\r\n"` on bytes; decode only after | Python never mixes `bytes` and `str` |
| Missing headers, curl rejecting responses | `+=` not `=`; `HTTP/1.1` exactly; no space before `:` | Exact framing; whitespace before the colon enables request smuggling |
| A bad request crashed the whole server | `try/except/finally` around each request | One client must never take the server down for everyone |
| Bad input returned 500 | Custom `BadRequest` → 400, caught **before** `except Exception` | 4xx = client's fault (don't retry), 5xx = ours (alert) |
| `int()` accepted `+5`, `5_000`, `²` | `re.fullmatch(r"[0-9]+", raw)` for `Content-Length` | Servers disagreeing on body length = request smuggling |
| `path[0]` crashed on an empty path | `target.startswith("/")` | Indexing crashes on empty strings; `startswith` can't |
| Wrong method returned 404 | 405 plus an `Allow` header | The path exists; tell the client what it can do |
| Browser blocked the API | CORS: preflight `OPTIONS` → 204 + `Allow-*`; `Allow-Origin` from an allow-list; `Vary: Origin` on every response | The browser enforces it, not the server; curl ignores it |
| Page on `127.0.0.1:3000` blocked, `localhost:3000` allowed | Origin = scheme + host + port, compared as a string | Same machine, different origin |
| `Failed to fetch` for both CORS and network errors | Read the DevTools status: `CORS error` vs `net::ERR_*` | Browsers hide the reason from JS on purpose |
| Thought the server was keep-alive | It closes after every response, so send `Connection: close` | Keep-alive on a single-threaded server lets one idle client block everyone |
| 400s produced no log line | Log once in `finally`; set `status` on every branch | One place to log means no branch can forget |

### Phase 3: Routing
| Problem | Fix | Why it matters |
| --- | --- | --- |
| A dict lookup matches only exact paths | Pattern routes like `/users/{id}` + segment matching | One route covers every ID |
| Didn't understand decorators | `@route("GET", "/")` is the same as `home = route("GET", "/")(home)` | The `@` line only passes one argument, so decorators with arguments need two layers |
| Every path matched every pattern | `return params` was inside the loop | Check indentation of returns in loops |
| Handler got `KeyError` | Strip the braces from `{id}` → `id`; reject empty segments | Small parsing details decide 404 vs 200 |
| Hard to tell which layer was broken | Test pure functions (`match`) with `assert`s before wiring them in | The start of unit testing (Lecture 26) |
| `'bytes' object has no attribute 'get'` | Build `Request(...)` with keyword arguments | Adding a dataclass field silently shifted positional values |
| OPTIONS broke after the router refactor | Handle preflight independently of route storage | That's why `CORSMiddleware` answers before routing |
| `/users/me` gave 422 in FastAPI | Declare `/users/me` **before** `/users/{user_id}` | FastAPI matches routes in declaration order |
| Handlers touching the `users` dict | `store.py` functions only | Phase 7 swaps in Postgres without touching handlers |
| `/users/1/` gave a 307 | Starlette's `redirect_slashes`; 307 keeps the method and body | `redirect_slashes=False` gives strict 404s like your raw server |
| Only DELETE had `status_code` | The default success code is 200; set it only when different (201 create, 204 no body) | `HTTPException` overrides it for errors |
| Two DELETEs returned 204, then 404 | Idempotent = same resulting **state**, not same response | A 204 must have no body |
| `time.sleep` inside `async def`: 5 calls took 5 s | Use plain `def` for blocking code; `async def` only when you `await` | A blocking call freezes the single event loop, so every request waits |
| Plain `def` vs `await`: how many threads? | `def` takes one pool thread per waiting request (about 40 max); `await` pauses on one thread | Threads cost memory and hit a pool limit; paused awaits are nearly free. Async never helps CPU-heavy work |

### Git
| Problem | Fix | Why it matters |
| --- | --- | --- |
| Pushed branch not shown on GitHub | Push branches explicitly (`git push -u origin <branch>`); the front page shows only `main` | Local branches stay local until pushed |
| Tagged before merging | Delete the tag (locally and remotely), merge, `git pull`, then tag | `git tag` labels whatever commit you're on |
| When to commit and push | At every working point; push feature branches freely; squash on merge if you want one commit | Commits are free save points |
| Revisiting old phases | Tags (`git switch --detach phase-2`) and merged PR pages | Deleting a merged branch loses nothing |
