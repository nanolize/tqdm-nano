"""TelegramIO: the file-like object that keeps one Telegram message up to date."""
import collections
import socketserver
import ssl
import threading
from concurrent.futures import Future, wait

import pytest

from tqdm import TqdmWarning
from tqdm.contrib.telegram import TelegramIO
from tqdm.contrib.utils_worker import MonoWorker

# A stand-in for the Telegram bot API, so that no test touches the network.  The leaf talks
# HTTPS to api.telegram.org; the tests point the standard proxy variables at a local server
# that accepts the tunnel, speaks TLS as that host (with the throwaway, test-only certificate
# below, trusted through the CA-bundle variables) and records what the leaf sent.
CA_PEM = """-----BEGIN CERTIFICATE-----
MIIBnDCCAUOgAwIBAgIUROJOq+sg0SitvtUegSSeMyRKhvMwCgYIKoZIzj0EAwIw
GzEZMBcGA1UEAwwQbmFub2xpemUgdGVzdCBDQTAgFw0yNjEyMDIwMzUzNTlaGA8y
MTI2MTEwODAzNTM1OVowGzEZMBcGA1UEAwwQbmFub2xpemUgdGVzdCBDQTBZMBMG
ByqGSM49AgEGCCqGSM49AwEHA0IABKZnzwc9BxcouacEcKX2X7wYnPs1pCZ+QqxX
eZhzOIjydm7Bsd0cj0XJb3uSZPAapHnsMiSFq4rqXYpHjY+Inc2jYzBhMB0GA1Ud
DgQWBBTfRCaaB4KIbrIbP18A625r+OdT7zAfBgNVHSMEGDAWgBTfRCaaB4KIbrIb
P18A625r+OdT7zAPBgNVHRMBAf8EBTADAQH/MA4GA1UdDwEB/wQEAwIBBjAKBggq
hkjOPQQDAgNHADBEAiAXxlszv0t5gi1/yUTbdjSqvb6DFEjrMChn4hCbGC9sDwIg
d/W1zd7jrhaj7POaE8VHvg+owDjslwfUpqUiUcallu4=
-----END CERTIFICATE-----
"""
HOST_PEM = """-----BEGIN CERTIFICATE-----
MIIBzTCCAXSgAwIBAgIUaLlh/uU27eM6AYBMUUBogJbhNTcwCgYIKoZIzj0EAwIw
GzEZMBcGA1UEAwwQbmFub2xpemUgdGVzdCBDQTAgFw0yNjEyMDIwMzUzNTlaGA8y
MTI2MTEwODAzNTM1OVowGzEZMBcGA1UEAwwQYXBpLnRlbGVncmFtLm9yZzBZMBMG
ByqGSM49AgEGCCqGSM49AwEHA0IABD1a/vPCf2oLxV6RW9wXXVN7zzAGUQAPVdTU
svY2+HlRl9tBZZjhhiTKIW7ZZ6WBUi5F2Mm0u/urqbNbWRVo1PCjgZMwgZAwDAYD
VR0TAQH/BAIwADAOBgNVHQ8BAf8EBAMCB4AwEwYDVR0lBAwwCgYIKwYBBQUHAwEw
GwYDVR0RBBQwEoIQYXBpLnRlbGVncmFtLm9yZzAdBgNVHQ4EFgQUI3lTnM2JrlYy
jYNXfYpBHY/gPekwHwYDVR0jBBgwFoAU30QmmgeCiG6yGz9fAOtua/jnU+8wCgYI
KoZIzj0EAwIDRwAwRAIgBXa/PiaU61DOQgMcud1Ua0iEqSKAr3TUh1n3D8bVdKwC
IF8pu0FHsga2lTKUUV/+R3EQcUS3vvfxlW0iLW9pSz/r
-----END CERTIFICATE-----
-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgG9LaCknCr2UWJU7n
Z/CESV2OU9eXu5DynaX1/TgUBh2hRANCAAQ9Wv7zwn9qC8VekVvcF11Te88wBlEA
D1XU1LL2Nvh5UZfbQWWY4YYkyiFu2WelgVIuRdjJtLv7q6mzW1kVaNTw
-----END PRIVATE KEY-----
"""
PROXY_VARIABLES = ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy")
BUNDLE_VARIABLES = ("REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "SSL_CERT_FILE")
CLEARED_VARIABLES = ("NO_PROXY", "no_proxy", "SSL_CERT_DIR")
CREATED = (200, "OK", '{"ok":true,"result":{"message_id":42}}')
RATE_LIMITED = (429, "Too Many Requests", '{"ok":false,"error_code":429}')
NOT_FOUND = (404, "Not Found", '{"ok":false,"error_code":404}')


def unquote(text):
    head, *rest = text.replace("+", " ").encode("ascii").split(b"%")
    return (head + b"".join(bytes.fromhex(part[:2].decode("ascii")) + part[2:]
                            for part in rest)).decode("utf-8")


def read_head(sock):
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = sock.recv(4096)
        if not chunk:
            return None, b""
        data += chunk
    head, rest = data.split(b"\r\n\r\n", 1)
    return head.decode("latin-1").split("\r\n"), rest


class FakeTelegram:
    """Records every call made to the stand-in API as (method, path, form)."""

    def __init__(self, directory):
        self.calls = []
        self.tunnels = []
        self.create_replies = collections.deque()
        self.changed = threading.Condition()
        host_file = directory / "host.pem"
        host_file.write_text(HOST_PEM, encoding="ascii")
        self.ca_file = directory / "ca.pem"
        self.ca_file.write_text(CA_PEM, encoding="ascii")
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.load_cert_chain(str(host_file))
        api = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                api.serve(self.request)

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, request, client_address):
                pass

        self.server = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.02,),
                                       daemon=True)
        self.thread.start()

    def serve(self, sock):
        lines, rest = read_head(sock)
        if not lines:
            return
        verb, target = lines[0].split(" ")[:2]
        if verb != "CONNECT":
            sock.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
            return
        with self.changed:
            self.tunnels.append(target)
        sock.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
        with self.tls.wrap_socket(sock, server_side=True) as secure:
            lines, body = read_head(secure)
            if not lines:
                return
            method, path = lines[0].split(" ")[:2]
            headers = dict(line.split(": ", 1) for line in lines[1:])
            length = int({k.lower(): v for k, v in headers.items()}.get("content-length", 0))
            while len(body) < length:
                body += secure.recv(4096)
            form = {}
            for pair in body.decode("ascii").split("&"):
                if pair:
                    key, value = pair.split("=", 1)
                    form[unquote(key)] = unquote(value)
            status, reason, text = CREATED
            if path.endswith("/sendMessage") and self.create_replies:
                status, reason, text = self.create_replies.popleft()
            elif not path.endswith("/sendMessage"):
                text = '{"ok":true,"result":true}'
            with self.changed:
                self.calls.append((method, path, form))
                self.changed.notify_all()
            secure.sendall((f"HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\n"
                            f"Content-Length: {len(text)}\r\nConnection: close\r\n\r\n{text}"
                            ).encode("ascii"))

    def wait_calls(self, count, timeout=20):
        """The first `count` calls, once that many have arrived."""
        with self.changed:
            if not self.changed.wait_for(lambda: len(self.calls) >= count, timeout):
                raise TimeoutError(f"{count} calls expected, got {self.calls}")
            return list(self.calls)

    def wait_text(self, text, timeout=20):
        """All calls so far, once one with the form field `text` has arrived."""
        with self.changed:
            if not self.changed.wait_for(
                lambda: any(call[2].get("text") == text for call in self.calls), timeout
            ):
                raise TimeoutError(f"no call with text {text!r} in {self.calls}")
            return list(self.calls)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(10)


@pytest.fixture
def api(tmp_path, monkeypatch):
    fake = FakeTelegram(tmp_path)
    for name in PROXY_VARIABLES:
        monkeypatch.setenv(name, fake.url)
    for name in BUNDLE_VARIABLES:
        monkeypatch.setenv(name, str(fake.ca_file))
    for name in CLEARED_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    yield fake
    fake.stop()


def created(token="tok", chat_id="77"):
    return ("POST", f"/bot{token}/sendMessage",
            {"text": "`TelegramIO`", "chat_id": chat_id, "parse_mode": "MarkdownV2"})


def edited(text, token="tok", chat_id="77", message_id="42"):
    return ("POST", f"/bot{token}/editMessageText",
            {"text": f"`{text}`", "chat_id": chat_id, "message_id": message_id,
             "parse_mode": "MarkdownV2"})


def finished(future):
    assert isinstance(future, Future)
    done = wait([future], timeout=20).done
    assert len(done) == 1
    return future


def test_init_creates_one_message_in_the_chat(api):
    tgio = TelegramIO("123:abc", "-1001")
    assert isinstance(tgio, MonoWorker)
    assert api.tunnels == ["api.telegram.org:443"]
    assert api.wait_calls(1) == [created("123:abc", "-1001")]


def test_message_id_is_the_created_message_and_is_not_requested_again(api):
    tgio = TelegramIO("tok", "77")
    assert tgio.message_id == 42
    assert tgio.message_id == 42
    finished(tgio.write("after"))
    # still one creation: the id was kept, and the edit names it
    assert api.wait_calls(2) == [created(), edited("after")]


def test_write_replaces_the_text_of_the_message(api):
    tgio = TelegramIO("tok", "77")
    future = finished(tgio.write("hello world"))
    assert future.exception() is None
    assert api.wait_calls(2) == [created(), edited("hello world")]


@pytest.mark.parametrize("given, sent", [
    ("", "..."),
    ("x", "x"),
    ("  padded  ", "padded"),
    ("\r 10%|#         | 1/10\r", "10%|#         | 1/10"),
    ("a\rb", "ab"),
    ("50%|\u2588\u2588\u2588     | 1/2", "50%|\u2588\u2588\u2588     | 1/2"),
    ("a&b=c d+e", "a&b=c d+e"),
])
def test_write_drops_carriage_returns_and_outer_blanks(api, given, sent):
    tgio = TelegramIO("tok", "77")
    finished(tgio.write(given))
    assert api.wait_calls(2) == [created(), edited(sent)]


def test_write_skips_text_the_message_already_shows(api):
    tgio = TelegramIO("tok", "77")
    # the new message shows the class name
    assert tgio.write("TelegramIO") is None
    finished(tgio.write("same"))
    assert tgio.write("same") is None
    assert tgio.write("\r same \r") is None
    finished(tgio.write(""))
    assert tgio.write("") is None
    assert tgio.write("...") is None
    # a text shown earlier is new again once another replaced it
    finished(tgio.write("same"))
    assert api.wait_calls(4) == [created(), edited("same"), edited("..."), edited("same")]


def test_successive_writes_arrive_in_order(api):
    tgio = TelegramIO("tok", "77")
    for text in ("one", "two", "three"):
        finished(tgio.write(text))
    assert api.wait_calls(4) == [created(), edited("one"), edited("two"), edited("three")]


def test_two_objects_keep_their_own_token_and_chat(api):
    first = TelegramIO("tok-a", "1")
    second = TelegramIO("tok-b", "2")
    finished(first.write("for a"))
    finished(second.write("for b"))
    assert api.wait_calls(4) == [
        created("tok-a", "1"), created("tok-b", "2"),
        edited("for a", "tok-a", "1"), edited("for b", "tok-b", "2")]


def test_rate_limited_creation_warns_and_is_retried_on_the_next_use(api):
    api.create_replies.extend([RATE_LIMITED, RATE_LIMITED])
    with pytest.warns(TqdmWarning) as caught:
        tgio = TelegramIO("tok", "77")
    assert [str(item.message) for item in caught] == [
        "Creation rate limit: try increasing `mininterval`."]
    # no message yet: nothing can be edited, and the creation is tried again
    with pytest.warns(TqdmWarning) as caught:
        assert tgio.write("lost") is None
    assert [str(item.message) for item in caught] == [
        "Creation rate limit: try increasing `mininterval`."]
    assert api.wait_calls(2) == [created(), created()]
    # the third creation succeeds
    assert tgio.message_id == 42
    finished(tgio.write("kept"))
    assert api.wait_calls(4) == [created(), created(), created(), edited("kept")]


def test_refused_creation_is_reported_on_stdout_and_leaves_no_message(api, capsys):
    api.create_replies.extend([NOT_FOUND, NOT_FOUND, NOT_FOUND])
    tgio = TelegramIO("bad", "77")
    assert tgio.message_id is None
    assert tgio.write("lost") is None
    out, err = capsys.readouterr()
    lines = out.splitlines()
    assert len(lines) == 3
    assert all("404" in line for line in lines)
    assert err == ""
    assert api.wait_calls(3) == [created("bad")] * 3
    # once the API accepts the bot, the same object works
    assert tgio.message_id == 42
    finished(tgio.write("found"))
    assert api.wait_calls(5)[3:] == [created("bad"), edited("found", "bad")]


def test_delete_hands_back_a_future_without_blocking_or_raising(api):
    tgio = TelegramIO("tok", "77")
    finished(tgio.write("shown"))
    finished(tgio.delete())
    # the object can still be written to afterwards
    finished(tgio.write("again"))
    calls = api.wait_text("`again`")
    assert calls[:2] == [created(), edited("shown")]
    assert calls[-1] == edited("again")
