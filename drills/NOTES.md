Phase 1.1
 Break it:
    Remove Host. Explain: why does HTTP/1.1 require it? (Many sites share one IP.)
    How a keep-alive client knows a response is finished, using Content-Length.
    Why that fails when a body is chunked, and how chunked encoding marks its own end with hex sizes and a 0 chunk.
    Remove Connection: close. Explain: why does the loop hang? (Keep-alive.)
    Drop the final \r\n. Explain: how does a server know where headers end?
