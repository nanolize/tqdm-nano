import logging

try:
    from slack_sdk import WebClient
except ImportError:
    raise ImportError("Please `pip install slack-sdk`")

from ..auto import tqdm as tqdm_auto
from ..utils import envwrap
from .utils_worker import MonoWorker

__author__ = {"github.com/": ["0x2b3bfa0", "casperdcl"]}
__all__ = ['SlackIO', 'tqdm_slack', 'tsrange', 'tqdm', 'trange']


class SlackIO(MonoWorker):
    """File-like that posts one message to a channel and edits it in the background."""
    def __init__(self, token, channel):
        super().__init__()
        self.client = WebClient(token=token)
        self.text = self.__class__.__name__
        try:
            self.message = self.client.chat_postMessage(channel=channel, text=self.text)
        except Exception as e:
            tqdm_auto.write(str(e))
            self.message = None

    def write(self, s):
        if not s:
            s = "..."
        s = s.replace('\r', '').strip()
        if s == self.text:
            return
        message = self.message
        if message is None:
            return
        self.text = s
        try:
            return self.submit(self.client.chat_update, channel=message['channel'],
                               ts=message['ts'], text='`' + s + '`')
        except Exception as e:
            tqdm_auto.write(str(e))


class tqdm_slack(tqdm_auto):  # pylint: disable=inconsistent-mro
    """`token` and `channel` default to the environment's TQDM_SLACK_TOKEN and TQDM_SLACK_CHANNEL;
    `mininterval` is at least 1.5 seconds."""
    @envwrap("tqdm", "slack", is_method=True)
    def __init__(self, *args, token=None, channel=None, **kwargs):
        if not kwargs.get('disable'):
            kwargs = kwargs.copy()
            logging.getLogger("HTTPClient").setLevel(logging.WARNING)
            self.sio = SlackIO(token, channel)
            kwargs['mininterval'] = max(1.5, kwargs.get('mininterval', 1.5))
        super().__init__(*args, **kwargs)

    def display(self, **kwargs):  # pylint: disable=arguments-differ
        super().display(**kwargs)
        fmt = self.format_dict
        if fmt.get('bar_format', None):
            fmt['bar_format'] = fmt['bar_format'].replace(
                '<bar/>', '`{bar:10}`').replace('{bar}', '`{bar:10u}`')
        elif self.total:
            fmt['bar_format'] = '{l_bar}`{bar:10}`{r_bar}'
        if fmt['ascii'] is False:
            fmt['ascii'] = [":black_square:", ":small_blue_diamond:", ":large_blue_diamond:",
                            ":large_blue_square:"]
            fmt['ncols'] = 336
        self.sio.write(self.format_meter(**fmt))

    def clear(self, *args, **kwargs):
        super().clear(*args, **kwargs)
        if not self.disable:
            self.sio.write("")


def tsrange(*args, **kwargs):
    return tqdm_slack(range(*args), **kwargs)


tqdm = tqdm_slack
trange = tsrange
