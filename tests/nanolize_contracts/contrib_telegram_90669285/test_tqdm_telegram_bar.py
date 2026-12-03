"""tqdm_telegram: a progress bar that also shows itself in a Telegram message."""
import collections
import io
import socketserver
import ssl
import threading

import pytest

from tqdm import TqdmWarning
from tqdm.auto import tqdm as tqdm_auto
from tqdm.contrib.telegram import tqdm, tqdm_telegram, trange, ttgrange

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


FULL = "\u2588"


def created(token="tok", chat_id="77"):
    return ("POST", f"/bot{token}/sendMessage",
            {"text": "`TelegramIO`", "chat_id": chat_id, "parse_mode": "MarkdownV2"})


def edited(text, token="tok", chat_id="77"):
    return ("POST", f"/bot{token}/editMessageText",
            {"text": f"`{text}`", "chat_id": chat_id, "message_id": "42",
             "parse_mode": "MarkdownV2"})


def test_new_bar_creates_a_message_and_shows_itself_in_it(api):
    bar = tqdm_telegram(total=3, token="123:abc", chat_id="-1001", file=io.StringIO())
    try:
        assert isinstance(bar, tqdm_auto)
        assert api.wait_calls(2) == [
            created("123:abc", "-1001"),
            edited("0%|          | 0/3 [00:00<?, ?it/s]", "123:abc", "-1001")]
        assert api.tunnels[0] == "api.telegram.org:443"
    finally:
        bar.close()


def test_updates_clear_and_close_follow_the_bar(api):
    out = io.StringIO()
    bar = tqdm_telegram(total=4, token="tok", chat_id="77", file=out, mininterval=0,
                        bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt}")
    try:
        assert api.wait_calls(2) == [created(), edited("0%|          | 0/4")]
        bar.update(1)
        assert api.wait_calls(3)[2] == edited("25%|" + FULL * 2 + "\u258c       | 1/4")
        bar.update(1)
        assert api.wait_calls(4)[3] == edited("50%|" + FULL * 5 + "     | 2/4")
        bar.clear()
        assert api.wait_calls(5)[4] == edited("...")
        bar.update(2)
        assert api.wait_calls(6)[5] == edited("100%|" + FULL * 10 + "| 4/4")
        # the bar is also still drawn on its own file
        assert "| 4/4" in out.getvalue()
    finally:
        bar.close()
    # closing a bar that is left shows it once more: the same text, so nothing new is sent;
    # a second close does nothing
    assert bar.close() is None
    other = tqdm_telegram(total=1, token="tok", chat_id="77", file=io.StringIO(),
                          bar_format="{n_fmt} of {total_fmt}")
    other.close()
    calls = api.wait_text("`0 of 1`")
    assert calls[6:] == [created(), edited("0 of 1")]


def test_display_sends_the_current_state_on_request(api):
    bar = tqdm_telegram(total=2, token="tok", chat_id="77", file=io.StringIO(),
                        mininterval=3600, miniters=100, bar_format="{n_fmt}/{total_fmt}")
    try:
        assert api.wait_calls(2) == [created(), edited("0/2")]
        bar.update(1)  # too soon and too little for a refresh of its own
        bar.display()
        assert api.wait_calls(3)[2] == edited("1/2")
    finally:
        bar.close()


@pytest.mark.parametrize("bar_format, expected", [
    ("{bar}|{n_fmt}", FULL * 5 + "     |1"),
    ("<bar/>|{n_fmt}", FULL * 5 + "     |1"),
    ("[{bar}] and [<bar/>]", "[" + FULL * 5 + "     ] and [" + FULL * 5 + "     ]"),
    ("{desc}{percentage:3.0f}%", "50%"),
])
def test_bar_of_a_format_is_ten_unicode_cells_in_the_message(api, bar_format, expected):
    bar = tqdm_telegram(total=2, initial=1, token="tok", chat_id="77", file=io.StringIO(),
                        bar_format=bar_format)
    try:
        assert api.wait_calls(2) == [created(), edited(expected)]
    finally:
        bar.close()


def test_ascii_bar_is_still_unicode_in_the_message(api):
    out = io.StringIO()
    bar = tqdm_telegram(total=2, initial=1, token="tok", chat_id="77", file=out, ascii=True,
                        ncols=20, bar_format="{bar}|{n_fmt}")
    try:
        assert api.wait_calls(2) == [created(), edited(FULL * 5 + "     |1")]
        assert FULL not in out.getvalue()
        assert "#" in out.getvalue()
    finally:
        bar.close()


def test_iterating_ends_with_the_finished_bar(api):
    seen = []
    for item in tqdm_telegram("abc", token="tok", chat_id="77", file=io.StringIO(),
                              mininterval=0, desc="load", bar_format="{desc} {n_fmt}/{total_fmt}"):
        seen.append(item)
    assert seen == ["a", "b", "c"]
    calls = api.wait_text("`load 3/3`")
    assert calls[0] == created()
    assert calls[-1] == edited("load 3/3")
    # a pending edit may be replaced by a newer one, but none arrives out of order
    texts = [call[2]["text"] for call in calls[1:]]
    steps = [f"`load {n}/3`" for n in range(4)]
    assert set(texts) <= set(steps)
    assert texts == sorted(set(texts), key=steps.index)
    assert all(call[1] == "/bottok/editMessageText" for call in calls[1:])


@pytest.mark.parametrize("make", [ttgrange, trange])
def test_range_shortcuts_make_a_telegram_bar_over_a_range(api, make):
    bar = make(1, 7, 2, token="tok", chat_id="77", file=io.StringIO(), mininterval=0,
               bar_format="{n_fmt}/{total_fmt}")
    assert isinstance(bar, tqdm_telegram)
    assert bar.total == 3
    assert list(bar) == [1, 3, 5]
    calls = api.wait_text("`3/3`")
    assert calls[:2] == [created(), edited("0/3")]
    assert calls[-1] == edited("3/3")


def test_tqdm_alias_makes_a_telegram_bar(api):
    bar = tqdm([10, 20], token="tok", chat_id="77", file=io.StringIO(), mininterval=0,
               bar_format="{n_fmt}/{total_fmt}")
    assert isinstance(bar, tqdm_telegram)
    assert list(bar) == [10, 20]
    assert api.wait_text("`2/2`")[-1] == edited("2/2")


def test_bar_that_is_not_left_closes_cleanly(api):
    bar = tqdm_telegram(total=2, token="tok", chat_id="77", file=io.StringIO(), leave=False,
                        mininterval=0, bar_format="{n_fmt}/{total_fmt}")
    assert api.wait_calls(2) == [created(), edited("0/2")]
    bar.update(2)
    assert api.wait_calls(3)[2] == edited("2/2")
    assert bar.close() is None
    assert bar.close() is None
    assert bar.n == 2


def test_disabled_bar_never_contacts_telegram(api):
    out = io.StringIO()
    bar = tqdm_telegram(range(3), token="tok", chat_id="77", file=out, disable=True)
    assert list(bar) == [0, 1, 2]
    assert bar.clear() is None
    assert bar.close() is None
    disabled_range = ttgrange(2, token="tok", chat_id="77", file=out, disable=True)
    assert list(disabled_range) == [0, 1]
    disabled_range.close()
    assert out.getvalue() == ""
    # an enabled bar made afterwards is the first to reach the API
    enabled = tqdm_telegram(total=1, token="tok", chat_id="77", file=io.StringIO(),
                            bar_format="{n_fmt}/{total_fmt}")
    enabled.close()
    assert api.wait_calls(2) == [created(), edited("0/1")]
    assert api.tunnels == ["api.telegram.org:443"] * 2


def test_rate_limited_bar_warns_and_keeps_counting(api):
    api.create_replies.extend([RATE_LIMITED, RATE_LIMITED])
    with pytest.warns(TqdmWarning) as caught:
        # creating the bar asks for a message, and so does its first display
        bar = tqdm_telegram(total=2, token="tok", chat_id="77", file=io.StringIO(),
                            mininterval=0, bar_format="{n_fmt}/{total_fmt}")
    try:
        assert [str(item.message) for item in caught] == [
            "Creation rate limit: try increasing `mininterval`."] * 2
        bar.update(1)
        assert api.wait_calls(4) == [created(), created(), created(), edited("1/2")]
        assert bar.n == 1
    finally:
        bar.close()
