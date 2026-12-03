from warnings import warn

from requests import Session

from ..auto import tqdm as tqdm_auto
from ..std import TqdmWarning
from ..utils import envwrap
from .utils_worker import MonoWorker

__author__ = {"github.com/": ["casperdcl"]}
__all__ = ['TelegramIO', 'tqdm_telegram', 'ttgrange', 'tqdm', 'trange']


class TelegramIO(MonoWorker):
    """File-like that keeps one bot message in a chat and edits it in the background."""
    API = 'https://api.telegram.org/bot'

    def __init__(self, token, chat_id):
        super().__init__()
        self.token = token
        self.chat_id = chat_id
        self.session = Session()
        self.text = self.__class__.__name__
        self.message_id  # sends the message

    @property
    def message_id(self):
        """Sent on first use; None, and tried again next time, when that fails."""
        if hasattr(self, '_message_id'):
            return self._message_id
        try:
            req = self.session.post(
                f'{self.API}{self.token}/sendMessage',
                data={'text': f"`{self.text}`", 'chat_id': self.chat_id,
                      'parse_mode': 'MarkdownV2'})
            res = req.json()
            req.raise_for_status()
        except Exception as e:
            if req.status_code == 429:
                warn("Creation rate limit: try increasing `mininterval`.",
                     TqdmWarning, stacklevel=2)
            else:
                tqdm_auto.write(str(e))
        else:
            self._message_id = res['result']['message_id']
            return self._message_id

    def write(self, s):
        if not s:
            s = "..."
        s = s.replace('\r', '').strip()
        if s == self.text:
            return  # the API rejects an unchanged message
        message_id = self.message_id
        if message_id is None:
            return
        self.text = s
        try:
            return self.submit(
                self.session.post, f'{self.API}{self.token}/editMessageText',
                data={'text': f"`{s}`", 'chat_id': self.chat_id,
                      'message_id': message_id, 'parse_mode': 'MarkdownV2'})
        except Exception as e:
            tqdm_auto.write(str(e))

    def delete(self):
        try:
            return self.submit(
                self.session.post, '{self.API}{self.token}/deleteMessage',
                data={'chat_id': self.chat_id, 'message_id': self.message_id})
        except Exception as e:
            tqdm_auto.write(str(e))


class tqdm_telegram(tqdm_auto):  # pylint: disable=inconsistent-mro
    """`token` and `chat_id` default to the environment's TQDM_TELEGRAM_TOKEN and
    TQDM_TELEGRAM_CHAT_ID."""
    @envwrap("tqdm", "telegram", is_method=True)
    def __init__(self, *args, token=None, chat_id=None, **kwargs):
        if not kwargs.get('disable'):
            kwargs = kwargs.copy()
            self.tgio = TelegramIO(token, chat_id)
        super().__init__(*args, **kwargs)

    def display(self, **kwargs):  # pylint: disable=arguments-differ
        super().display(**kwargs)
        fmt = self.format_dict
        if fmt.get('bar_format', None):
            fmt['bar_format'] = fmt['bar_format'].replace(
                '<bar/>', '{bar:10u}').replace('{bar}', '{bar:10u}')
        self.tgio.write(self.format_meter(**fmt))

    def clear(self, *args, **kwargs):
        super().clear(*args, **kwargs)
        if not self.disable:
            self.tgio.write("")

    def close(self):
        if self.disable:
            return
        super().close()
        if not (self.leave or (self.leave is None and self.pos == 0)):
            self.tgio.delete()


def ttgrange(*args, **kwargs):
    return tqdm_telegram(range(*args), **kwargs)


tqdm = tqdm_telegram
trange = ttgrange
