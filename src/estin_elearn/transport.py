"""HTTPS requests to Moodle over connections that stay open, because opening one takes as long as a request."""

import gzip
import ssl
from functools import lru_cache
from http.client import HTTPException, HTTPSConnection
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener, getproxies, proxy_bypass

HOST = "elearn.estin.dz"
HEADERS = {"Content-Type": "application/x-www-form-urlencoded", "Accept-Encoding": "gzip"}
TIMEOUT = 30
_idle: list[HTTPSConnection] = []  # list.append and list.pop are safe between threads.


@lru_cache(1)
def tls() -> ssl.SSLContext:
    """One shared context: loading the system's certificates again for every request is slow."""
    return ssl.create_default_context()


def https() -> HTTPSHandler:
    return HTTPSHandler(context=tls())


def _exchange(connection: HTTPSConnection, path: str, data: bytes) -> bytes:
    try:
        connection.request("POST", path, data, HEADERS)
        response = connection.getresponse()
        body = response.read()
        # A redirect is refused too, so the token in the body never goes elsewhere.
        if response.status != 200:
            raise HTTPException(f"HTTP {response.status}")
        if response.getheader("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
    except BaseException:
        connection.close()
        raise
    if response.will_close:
        connection.close()
    else:
        _idle.append(connection)
    return body


def post(path: str, data: bytes) -> bytes:
    """Send a request that only reads. Raises OSError or HTTPException."""
    if getproxies().get("https") and not proxy_bypass(HOST):
        with build_opener(https(), ProxyHandler()).open(Request(f"https://{HOST}{path}", data=data), timeout=TIMEOUT) as response:
            if response.url != f"https://{HOST}{path}":
                raise HTTPException("Redirected")
            return response.read()
    try:
        connection = _idle.pop()
    except IndexError:
        pass
    else:
        try:
            return _exchange(connection, path, data)
        except (ConnectionError, HTTPException, ssl.SSLError):
            pass  # The server closed it while idle. Reading twice is harmless, so use a new one.
    return _exchange(HTTPSConnection(HOST, timeout=TIMEOUT, context=tls()), path, data)
