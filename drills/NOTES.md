Phase 1.1
 Break it:
    Remove Host. Explain: why does HTTP/1.1 require it? (Many sites share one IP.)
    How a keep-alive client knows a response is finished, using Content-Length.
    Why that fails when a body is chunked, and how chunked encoding marks its own end with hex sizes and a 0 chunk.
    Remove Connection: close. Explain: why does the loop hang? (Keep-alive.)
    Drop the final \r\n. Explain: how does a server know where headers end?

---

## Insights log (maintained by Claude)
Format: **Problem → Fix → Why it matters → Example.** Your own Explain answers stay above this line.

### General rules (distilled from Phases 1–5)
Rules that held across every phase. Each one cost us a bug or a design decision.

| # | Rule | Where we hit it |
| --- | --- | --- |
| 1 | **Never trust client input.** Any lookup keyed by client-supplied data must handle "not found"; attackers and buggy clients send keys you never stored | `_refresh_tokens[_hash(token)]` → `KeyError` → 500; fix: `.get()` → 401 |
| 2 | **Client mistakes must never produce a 500.** 4xx = the client's fault, 5xx = ours | `garbage` request line, `?x=1` target, missing `sub` claim, unknown refresh token all once returned 500 |
| 3 | **Validate at the boundary, strictly.** Parse untrusted input with explicit rules, not lenient converters | `int("5_000")` accepted for `Content-Length`; Pydantic models reject bad bodies before handlers run |
| 4 | **Normalize before you compare or store** | Header names lowercased; emails `strip().lower()` so `Asha@X.com` = `asha@x.com` |
| 5 | **Check-then-act on shared state must be atomic, and a lock only works if every access takes it** | Duplicate registrations; double `del` of a session; `logout-all` revoking without the refresh lock |
| 6 | **Don't mutate a collection while iterating over it** | `delete_user_sessions` deleting inside `for sid in _sessions` → `RuntimeError` |
| 7 | **Guards fail closed.** An auth check must end by denying; never fall through to `None` | `get_current_user` with no credentials returned `None` → 500 everywhere it was used |
| 8 | **Put cross-cutting checks in one place** (dependency or middleware) so no handler can forget them | `Depends(get_current_user)`; CORS headers merged in one spot; `CORSMiddleware` before routing |
| 9 | **Allow-list what goes out.** Never return internal objects directly; filter through an output model | `/users/me` without `-> UserOut` leaked `password_hash` |
| 10 | **Secrets never go in URLs, logs or git.** Body or header for transport; `.env` (git-ignored) for config; store only hashes | `RefreshIn` body, not `?refresh_token=`; `JWT_SECRET` in `.env`; `jar.txt` ignored |
| 11 | **Don't let attacker-controlled data choose security behavior; verify the shape you rely on** | Pin `algorithms=["HS256"]` (`alg: none`); `require=["exp","sub"]` |
| 12 | **Indistinguishable failures, in message and in timing** | Same 401 for unknown email and wrong password, but 1 ms vs 96 ms still leaked |
| 13 | **Server-side state is revocable; stateless isn't** | Session deleted → 401 at once; JWT still 200 after `logout-all` until `exp` |
| 14 | **Explicit beats truthy.** Compare with `is None`, not `if x:` | ID `0` would read as "no user"; empty dict `{}` is a valid "matched" result |
| 15 | **Optional means a default.** A parameter without `= None` is required | Missing `sid` cookie → 422 instead of 401 |
| 16 | **Never block inside `async def`** | `time.sleep` in `async def` froze the event loop: 5 calls took 5 s |
| 17 | **One layer owns data access** | Handlers call `store.*` only, so Postgres can replace it untouched |
| 18 | **Test small pure functions in isolation before wiring them in** | `assert`s on `match()` caught the "every path matches" bug instantly |
| 19 | **A byte stream has no message boundaries; framing is your job.** Mark the end of variable text with a delimiter and the end of arbitrary bytes with a length | `\r\n\r\n` ends headers; `Content-Length` or chunked encoding ends the body |
| 20 | **Every read loop keeps what it read and stops on end-of-stream** | Discarded `recv` result → infinite wait; ignored `b""` → 100% CPU spin |
| 21 | **Lengths are counted in bytes, not characters** | `len("✓") == 1` but `len("✓".encode()) == 3`; `Content-Length` must use the bytes |
| 22 | **Clean up on every exit path** (`finally`, `with`), and put shared bookkeeping there too | `conn.close()` in `finally`; one access-log line per request from `finally` |
| 23 | **Fail fast on missing configuration** | `os.environ["JWT_SECRET"]` crashes at startup instead of failing at the first login |
| 24 | **Make retry-prone operations idempotent** | DELETE twice → same end state; logout with no or expired cookie → 204, not 401 |
| 25 | **Use the precise status code; each one tells the client what to do next** | 405 + `Allow`, 201 for create, 204 with no body, 409 for a duplicate email, 422 vs 400 |
| 26 | **Security-sensitive randomness comes from `secrets`; passwords get a slow, salted hash** | `secrets.token_urlsafe(32)` for session IDs; Argon2, never SHA-256, for passwords |
| 27 | **Store times in UTC, timezone-aware; do time arithmetic with `timedelta`** | `datetime.now(timezone.utc) + timedelta(seconds=3600)`; `+ 3600` raised `TypeError` |
| 28 | **Construct multi-field objects with keyword arguments** | Adding a dataclass field silently shifted the body into `query` with positional arguments |

### Phase 1: HTTP by hand
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| TCP is a byte stream with no message boundaries | A blank line ends the headers; `Content-Length` or chunked encoding ends the body | Every HTTP parser is built on these two rules | `...Content-Length: 5\r\n\r\nhello` → read headers to `\r\n\r\n`, then exactly 5 bytes |
| Client loop hung without `Connection: close` | Read the headers, then exactly `Content-Length` bytes; keep leftover bytes | `recv` returns `b""` only when the peer closes | 2 requests on one socket: leftover `b"HTTP/1.1 200..."` is the start of response 2 |
| example.com gave `body bytes: 0` | It used `Transfer-Encoding: chunked` | Servers that don't know the size stream chunks instead | `4\r\nWiki\r\n5\r\npedia\r\n0\r\n\r\n` → body `Wikipedia` |
| `recv(4096)` returned fewer bytes | `n` is only an upper limit; always loop | One `recv` is never guaranteed to be one message | `recv(65536)` on a 100 KB body returned chunks like 16384, 1448, ... |
| `(304)` in the curl TLS trace | It's the TLS 1.3 version (0x0304), not HTTP 304 | ALPN picks HTTP/2 vs HTTP/1.1 during the handshake | `ALPN: curl offers h2,http/1.1` → `server accepted h2` |
| HTTP/2 and HTTP/1.1 output looked different | Same meaning, different wire format | Header names are case-insensitive, so normalize them | HTTP/2 `404` vs HTTP/1.1 `404 Not Found`; `Content-Length` = `content-length` |

### Phase 2: Raw server
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| `Address already in use` on restart | `SO_REUSEADDR` before `bind()` | Old connections sit in TIME_WAIT for 30-60 s | Ctrl+C, restart at once → `OSError: [Errno 48]`; `netstat` shows `TIME_WAIT` |
| curl: `Couldn't connect` | The server must run in its own terminal | `accept()` blocking means "waiting for a client" | Terminal 1: `python3 server.py`; terminal 2: `curl ...` |
| Server hung or spun at 100% CPU | Every `recv` loop keeps what it read and stops on `b""` | Most networking hangs break one of these two rules | `conn.recv(4096)` with the result discarded → `rest` never grows |
| `TypeError` splitting bytes with a str | Use `b"\r\n\r\n"` on bytes; decode only after | Python never mixes `bytes` and `str` | `buf.split("\r\n\r\n")` ❌ → `buf.split(b"\r\n\r\n")` ✅ |
| Missing headers, curl rejecting responses | `+=` not `=`; `HTTP/1.1` exactly; no space before `:` | Exact framing; space before the colon enables smuggling | `"HTTP:/1.1"` → curl error; `"Content-Type : x"` → invalid header |
| A bad request crashed the server | `try/except/finally` around each request | One client must never take down the server | `/echo` returning a str instead of a dict → `(52) Empty reply` without try/except |
| Bad input returned 500 | `BadRequest` → 400, caught before `except Exception` | 4xx = client's fault (don't retry); 5xx = ours (alert) | `printf "garbage\r\n\r\n" \| nc ...` → 400, not 500 |
| `int()` accepted `+5`, `5_000`, `²` | `re.fullmatch(r"[0-9]+", raw)` | Servers disagreeing on body length = request smuggling | `int("5_000")` → 5000, but HTTP says invalid |
| `path[0]` crashed on an empty path | `target.startswith("/")` | Indexing crashes on empty strings | `GET ?x=1` → path `""` → `""[0]` raises `IndexError` |
| Wrong method returned 404 | 405 + `Allow` | The path exists; tell the client what works | `DELETE /` → `405`, `Allow: GET, OPTIONS` |
| Browser blocked the API | Preflight 204 + `Allow-*`; allow-listed `Allow-Origin`; `Vary: Origin` | The browser enforces CORS; curl ignores it | Log shows `OPTIONS /echo` 204, then `POST /echo` 200 |
| `127.0.0.1:3000` page blocked, `localhost:3000` allowed | Origin = scheme + host + port, compared as a string | Same machine, different origin | `allow_origins=["http://localhost:3000"]` rejects `http://127.0.0.1:3000` |
| `Failed to fetch` for CORS and network errors alike | Read the DevTools status | Browsers hide the reason from JS on purpose | `CORS error` = blocked; `net::ERR_CONNECTION_REFUSED` = server down |
| Thought the server was keep-alive | It closes after every response, so send `Connection: close` | Keep-alive on one thread lets an idle client block everyone | `curl -v url url` → second request opens a new connection |
| 400s produced no log line | Log in `finally`; set `status` on every branch | One logging place means no branch can forget | `except BadRequest:` without `status = 400` → `status` stays `None`, no log |

### Phase 3: Routing
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| Dict lookup matches only exact paths | Pattern routes + segment matching | One route covers every ID | `/users/{id}` matches `/users/42` → `{"id": "42"}` |
| Didn't understand decorators | `@route("GET", "/")` = `home = route("GET", "/")(home)` | `@` passes exactly one argument, so decorators with arguments need two layers | `@register("GET", "/")` with 3 params → `TypeError: missing 'fn'` |
| Every path matched every pattern | `return params` was inside the loop | Check where returns sit in loops | First segments `""` == `""` → returned `{}` after one comparison |
| Handler got `KeyError` | Strip braces: `{id}` → `id`; reject empty segments | Small parsing details decide 404 vs 200 | `params["{id}"]` ❌; `/users/` must not match `/users/{id}` |
| Hard to tell which layer was broken | `assert`s on pure functions first | The start of unit testing | `assert match("/nope", "/") is None` |
| `'bytes' object has no attribute 'get'` | Build `Request(...)` with keyword arguments | A new field silently shifted positional values | `Request(..., rest[:n], query)` put the body into `query` |
| OPTIONS broke after the router refactor | Handle preflight independently of route storage | That's why `CORSMiddleware` runs before routing | Dict `setdefault("OPTIONS", ...)` stopped working once `ROUTES` became a list |
| `/users/me` gave 422 in FastAPI | Declare `/users/me` before `/users/{user_id}` | FastAPI matches in declaration order | `"me"` tried as `int` → 422 |
| Handlers touched the `users` dict | `store.py` functions only | Postgres swaps in later without touching handlers | `store.get_user(1)` instead of `users[1]` |
| `/users/1/` gave a 307 | Starlette's `redirect_slashes`; 307 keeps the method | `redirect_slashes=False` gives strict 404s | `curl -i .../users/1/` → `location: .../users/1` |
| Only DELETE had `status_code` | The default is 200; set it when the success code differs | `HTTPException` overrides it for errors | `@router.post(..., status_code=201)`, `@router.delete(..., status_code=204)` |
| Two DELETEs: 204, then 404 | Idempotent = same resulting state, not same response | A 204 must have no body | After both calls, user 2 is gone either way |
| `time.sleep` in `async def`: 5 calls took 5 s | Plain `def` for blocking code; `async def` only when awaiting | One blocking call freezes the event loop | `/slow-blocking` ≈ 5 s, `/slow-async` ≈ 1 s, `/slow-def` ≈ 1 s |
| `def` vs `await`: how many threads? | `def` takes one pool thread per waiting request (≈40 max); `await` pauses on one thread | Threads cost memory and hit a pool limit; async doesn't help CPU work | 50 calls: `/slow-def` ≈ 2 s, `/slow-async` ≈ 1 s |

### Phase 4: Request and response models
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| `UnboundLocalError` on `_next_id += 1` | `global _next_id` in the function | Assigning makes a name local; mutating a dict doesn't | `_notes[k] = v` needs no `global`; `_next_id += 1` does |
| Two simultaneous POSTs could get the same ID | `threading.Lock()` around the counter; Postgres generates IDs later | Plain `def` handlers run in a thread pool | Both threads read `_next_id = 5` → two notes with ID 5 |
| 422 with `loc: ["query", "title"]` | Take `note: NoteIn`, not `title: str, body: str` | Simple types come from the query; a Pydantic model comes from the body. `loc[0]` says where FastAPI looked | `def create_note(title: str)` expects `?title=first`; `def create_note(note: NoteIn)` reads `{"title": "first"}` |
| `datetime` can't go into JSON directly | Let a Pydantic model convert it: ISO 8601 string out, parsed back in | JSON has no date type; only a schema knows which strings are dates | `json.dumps({"t": now})` → `TypeError`; `NoteOut.created_at` → `"2026-12-18T11:59:00Z"` |
| Mixing up serialization, encoding and encryption | Serialization = object ↔ storable format; encoding = public reversible rule to bytes; encryption = needs a secret key | Encoding gives no secrecy: anyone can decode it | dict → `{"id": 1}`; `"✓"` → `e2 9c 93` or base64; HTTPS/TLS encrypts. A JWT payload is only base64, readable at jwt.io |
| When JSON isn't the best format | Protobuf / MessagePack: binary, smaller, faster; Protobuf adds a strict shared schema (gRPC) | JSON stays best for public APIs, browsers and debugging | Service-to-service traffic → Protobuf; a browser-facing API → JSON |
| Four kinds of bad request body | All return 422; read `detail[].type` and `loc` | One status code for every input error; the client must read `type` to tell them apart | Broken JSON → `json_invalid`; no title → `missing` at `["body","title"]`; 200 chars → `string_too_long`; `text/csv` → body rejected |
| An extra `secret` key in the returned dict | `-> NoteOut` drops it; remove the annotation and it leaks | The response model is a safety filter (Phase 5: `password_hash`) | `{"secret": "internal-only"}` appears only without `-> NoteOut` |
| Returned dict missing `title` | 500 `ResponseValidationError`, not 422 | 422 = the client sent bad data; 500 = your code produced bad output | The client did nothing wrong, so it gets a server error |
| Unknown field in the body | Ignored by default; `model_config = ConfigDict(extra="forbid")` makes it a 422 | Strict models catch typos and mass-assignment attempts | `{"title":"x","owner_id":99}` → 201, then `extra_forbidden` with `forbid` |
| Large integer IDs | Send them as strings | JavaScript numbers are exact only up to 2⁵³ | `JSON.parse('{"id": 12345678901234567890}').id` → `12345678901234567000` |
| Python types JSON lacks | FastAPI's `jsonable_encoder` converts them | Plain `json.dumps` would raise `TypeError` | `datetime` → ISO string; `{"a","b"}` → `["b","a"]` (order not guaranteed) |
| The same logic repeated in many handlers | Write it once as a dependency: `Annotated[dict, Depends(pagination)]` | FastAPI runs it first, fills its parameters from the request, and passes the result in | `?limit=500` → `pagination` returns `{"limit": 100, ...}` before the handler sees it |
| A dependency raises `HTTPException` | The handler never runs | Checks inside dependencies can't be skipped or forgotten: the basis of every auth check | `/notes/999` → 404, and `print("handler ran")` never prints |
| Dependency parameters | Validated and filled like a handler's (query, path, headers) | Bad input is rejected before your code runs | `?limit=abc` → 422 at `["query","limit"]`; `get_note_or_404(note_id)` is filled from `{note_id}` |

### Phase 5: Authentication
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| Same password hashed twice gives different hashes | A random salt is stored inside the hash string; `verify` reads it back out | Identical passwords don't produce identical hashes, so precomputed (rainbow) tables are useless | `$argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>`: one string holds algorithm, cost, salt and hash |
| Why a password hash must be slow | Use Argon2/bcrypt, never SHA-256 | Slowness limits how many guesses per second an attacker can try against a stolen database | 20 Argon2 hashes take seconds; 20 SHA-256 hashes take microseconds |
| Session IDs must be unguessable | `secrets.token_urlsafe(32)`, never `random` | A predictable ID lets anyone log in as anyone | 32 bytes = 256 random bits from the OS |
| JavaScript reading the session cookie | Set it `HttpOnly` (plus `SameSite=Lax`, and `Secure` in production) | An XSS bug can't steal an `HttpOnly` cookie; `SameSite` blocks cross-site POSTs carrying it | `document.cookie` in the console doesn't show `sid` |
| Sessions vanished on server restart | Keep sessions in a shared external store (Redis) in production | In-process memory dies with the process and isn't shared between server instances | After a reload, the old cookie → 401 |
| Revoking access | Stateful sessions: delete the server-side record | Logout takes effect immediately, and "log out everywhere" is one delete | `/logout-all` from one device → both devices get 401 |
| Logout without `get_current_user` | Delete whatever session the cookie names; always return success | Logout must be idempotent: an expired user clicking Logout shouldn't see a 401 | `POST /logout` with no cookie → 204 |
| Two registrations for the same email at once | Check and insert under one lock, with an email → id index | An index enforces uniqueness, like a DB `UNIQUE` constraint | `if email in _user_id_by_email: return None` inside `with _users_lock:` |
| Deleting from a dict while looping over it | Collect the keys first, then delete | Python stops with `RuntimeError` rather than skip or repeat items | `for sid in _sessions: del _sessions[sid]` ❌ → `to_delete = [...]`, then `pop` each ✅ |
| Check-then-act on shared data (`get`, then `del`) | One atomic step: `_sessions.pop(sid, None)`, or a lock | Plain `def` handlers run in parallel threads; another thread can act between the check and the act | Two requests with the same expired cookie: both see it, the second `del` raises `KeyError` → 500 |
| An auth check written inside each handler can be forgotten | Make it a dependency: `user: Annotated[dict, Depends(get_current_user)]` | The handler can't run for a logged-out caller: no session means a 401 before any handler code | `GET /me` without the `sid` cookie → 401, and `me()` never executes |
| Logged-out caller got 422 instead of 401 | Give optional inputs a default: `sid: Annotated[str \| None, Cookie()] = None` | A parameter without a default is required, so FastAPI rejects the request before your auth logic runs. `str \| None` alone doesn't make it optional | `GET /users/me` with no cookie → 422 "field required", instead of 401 |
| A session outlives its user | `get_current_user` re-checks that the user still exists, and raises 401 if not | A session only proves who someone *was* when they logged in; account state can change after that | Delete user 1 while their session is live → `/me` returned `200 null` |
| Same 401 message, but response time still reveals which emails exist | When the email is unknown, still run `verify_password` against a fixed dummy hash, so both paths do the same work | Identical messages don't stop enumeration if one path skips the slow hash | Measured: unknown email ≈ 1 ms per login, wrong password ≈ 96 ms |
| A guard dependency fell through and returned `None` | End every auth dependency with `raise HTTPException(401)`; annotate it `-> dict`, never `-> dict \| None` | Falling off the end of a function returns `None`, which turns "not logged in" into a 500 in every route that uses it | No cookie and no token → `/me` gave 500 (`ResponseValidationError`), `logout-all` gave 500 (`None["id"]`) |
| Accepting whatever algorithm the token header claims | Always pass `algorithms=["HS256"]` to `jwt.decode` | The header is attacker-controlled; without pinning, an `alg: none` token with no signature could pass | `jwt.encode({"sub": "1"}, None, algorithm="none")` → 401 |
| A validly signed token with an unexpected shape | Require the claims you read: `options={"require": ["exp", "sub"]}`; treat any parse failure as invalid | A good signature proves who issued the token, not that it has the fields your code expects | Signed token without `sub` → `KeyError` → 500 instead of 401 |
| A JWT can't be revoked | Keep access tokens short-lived (minutes), and add server-side state (refresh tokens, a denylist) where revocation matters | The server stores nothing, so it has nothing to delete: the token stays valid until `exp` | After `/logout-all`, the cookie session → 401, but the JWT → still 200 |
| One token can't give both a long login and fast revocation | Short access JWT (10 min) + long, server-stored refresh token (7 days), sent only to `/refresh` | Login length and theft window become separate numbers; revoking refresh tokens locks a user out within ≤10 min with no lookup on normal requests | 7-day JWT alone: stolen token works all week. With refresh tokens: `logout-all` → the next refresh fails |
| A stolen refresh token | Rotation (each refresh token works once) + reuse detection (a used token coming back → revoke all of that user's tokens) | A legitimate client never resends a used token, so reuse means a copy exists | Refresh R1 → R2; replay R1 → 401 and R2 is dead too |
| Storing refresh tokens | Store only `sha256(token)`; fast hashing is fine here | 256 random bits can't be brute-forced, and a deterministic hash allows direct lookup (Argon2's random salt wouldn't) | `_refresh_tokens[_hash(token)]`; passwords still need Argon2 |
| Looking up client-supplied keys with `d[key]` | Use `d.get(key)` and handle `None` | Clients and attackers send keys you never stored; `[...]` raises `KeyError` → 500 | Unknown or revoked refresh token → 500 instead of 401 (9 `KeyError`s in one test run) |
| A lock that only some code paths take | Every read and write of the shared data takes the lock; use a private `_locked` helper inside already-locked code | A lock protects data only if all access goes through it, and a plain `Lock` deadlocks if the same thread takes it twice | `logout-all` revoking without the lock while `/refresh` modifies the same dict |

### Git
| Problem | Fix | Why it matters | Example |
| --- | --- | --- | --- |
| Pushed branch not shown on GitHub | Push branches explicitly; the front page shows only `main` | Local branches stay local until pushed | `git push -u origin phase-3-routing`, then pick it in the branch dropdown |
| Tagged before merging | Delete the tag, merge, `git pull`, tag again | `git tag` labels whatever commit you're on | `git tag -d x && git push origin --delete x` |
| When to commit and push | At every working point; push feature branches freely; squash on merge | Commits are free save points | `git restore server.py` takes you back to the last commit |
| Revisiting old phases | Tags and merged PR pages | Deleting a merged branch loses nothing | `git switch --detach raw-server-final` |
