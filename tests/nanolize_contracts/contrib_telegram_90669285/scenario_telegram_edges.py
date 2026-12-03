"""Inputs at the edges of what the Telegram bar and its message object accept."""
import collections
import contextlib
import io
import os
import socketserver
import ssl
import threading
from concurrent.futures import wait

from tqdm.contrib.telegram import TelegramIO, tqdm_telegram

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


@contextlib.contextmanager
def fake_api(directory):
    fake = FakeTelegram(directory)
    names = PROXY_VARIABLES + BUNDLE_VARIABLES + CLEARED_VARIABLES
    before = {name: os.environ.get(name) for name in names}
    try:
        for name in PROXY_VARIABLES:
            os.environ[name] = fake.url
        for name in BUNDLE_VARIABLES:
            os.environ[name] = str(fake.ca_file)
        for name in CLEARED_VARIABLES:
            os.environ.pop(name, None)
        yield fake
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        fake.stop()


def shown(calls):
    return [[path, sorted(form.items())] for method, path, form in calls]


def written(directory, text):
    with fake_api(directory) as fake:
        tgio = TelegramIO("tok", "77")
        future = tgio.write(text)
        if future is None:
            return ["nothing sent", shown(fake.wait_calls(1))]
        wait([future], timeout=20)
        return shown(fake.wait_calls(2))


def bar_start(directory, **kwargs):
    with fake_api(directory) as fake:
        bar = tqdm_telegram(token="tok", chat_id="77", file=io.StringIO(), **kwargs)
        try:
            return shown(fake.wait_calls(2))
        finally:
            bar.close()


def scenario_write_blanks_only(tmp_path):
    return written(tmp_path, "   ")


def scenario_write_carriage_returns_only(tmp_path):
    return written(tmp_path, "\r\r")


def scenario_write_three_dots_to_new_message(tmp_path):
    return written(tmp_path, "...")


def scenario_write_text_with_backtick_and_newline(tmp_path):
    return written(tmp_path, "a`b\nc")


def scenario_write_non_ascii_text(tmp_path):
    return written(tmp_path, "caf\u00e9 \u2713")


def scenario_integer_chat_id(tmp_path):
    with fake_api(tmp_path) as fake:
        tgio = TelegramIO("tok", 12345)
        wait([tgio.write("n")], timeout=20)
        return shown(fake.wait_calls(2))


def scenario_creation_refused_with_404(tmp_path):
    with fake_api(tmp_path) as fake:
        fake.create_replies.append(NOT_FOUND)
        tgio = TelegramIO("bad", "77")
        return [tgio.message_id, shown(fake.wait_calls(2))]


def scenario_creation_rate_limited_twice(tmp_path):
    with fake_api(tmp_path) as fake:
        fake.create_replies.extend([RATE_LIMITED, RATE_LIMITED])
        tgio = TelegramIO("tok", "77")
        return [tgio.write("lost"), tgio.message_id, shown(fake.wait_calls(3))]


def scenario_bar_with_description_and_unit(tmp_path):
    return bar_start(tmp_path, total=5, desc="job", unit="B")


def scenario_bar_without_total(tmp_path):
    return bar_start(tmp_path)


def scenario_bar_with_zero_total(tmp_path):
    return bar_start(tmp_path, total=0)


def scenario_bar_with_initial_at_total(tmp_path):
    return bar_start(tmp_path, total=2, initial=2, bar_format="{l_bar}<bar/>{r_bar}",
                     unit="x", postfix="p")


def scenario_bar_format_without_bar(tmp_path):
    return bar_start(tmp_path, total=8, initial=3, bar_format="{desc}{n}/{total} {unit}")


def scenario_disabled_bar_clear_and_close(tmp_path):
    with fake_api(tmp_path) as fake:
        bar = tqdm_telegram(range(2), token="tok", chat_id="77", disable=True)
        return [list(bar), bar.clear(), bar.close(), bar.close(), fake.tunnels, fake.calls]
