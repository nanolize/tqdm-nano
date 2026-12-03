from warnings import warn

from requests import Session
from requests.utils import default_user_agent

from ..auto import tqdm as tqdm_auto
from ..std import TqdmWarning
from ..utils import envwrap
from ..version import __version__
from .utils_worker import MonoWorker

__author__ = {"github.com/": ["casperdcl", "guigoruiz1"]}
__all__ = ['DiscordIO', 'tqdm_discord', 'tdrange', 'tqdm', 'trange']


class DiscordIO(MonoWorker):
    """File-like that keeps one bot message in a channel and edits it in the background."""
    API = 'https://discord.com/api/v10'
    UA = f"tqdm (https://tqdm.github.io, {__version__}) {default_user_agent()}"

    def __init__(self, token, channel_id):
        super().__init__()
        self.token = token
        self.channel_id = channel_id
        self.session = Session()
        self.text = self.__class__.__name__
        self.message_id  # posts the message

    def _request(self, message_id=None, **kwargs):
        url = f'{self.API}/channels/{self.channel_id}/messages'
        if message_id is not None:
            url += f'/{message_id}'
        return url, dict(
            headers={'Authorization': f'Bot {self.token}', 'User-Agent': self.UA}, **kwargs)

    @property
    def message_id(self):
        """Posted on first use; None, and tried again next time, when that fails."""
        if hasattr(self, '_message_id'):
            return self._message_id
        try:
            url, kwargs = self._request(json={'content': f"`{self.text}`"})
            req = self.session.post(url, **kwargs)
            res = req.json()
            req.raise_for_status()
        except Exception as e:
            if req.status_code == 429:
                warn("Creation rate limit: try increasing `mininterval`.",
                     TqdmWarning, stacklevel=2)
            else:
                tqdm_auto.write(str(e))
        else:
            self._message_id = res['id']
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
            url, kwargs = self._request(message_id, json={'content': f"`{self.text}`"})
            return self.submit(self.session.patch, url, **kwargs)
        except Exception as e:
            tqdm_auto.write(str(e))

    def delete(self):
        try:
            url, kwargs = self._request(self.message_id)
            return self.submit(self.session.delete, url, **kwargs)
        except Exception as e:
            tqdm_auto.write(str(e))


class tqdm_discord(tqdm_auto):  # pylint: disable=inconsistent-mro
    """`token` and `channel_id` default to the environment's TQDM_DISCORD_TOKEN and
    TQDM_DISCORD_CHANNEL_ID."""
    @envwrap("tqdm", "discord", is_method=True)
    def __init__(self, *args, token=None, channel_id=None, **kwargs):
        if not kwargs.get('disable'):
            kwargs = kwargs.copy()
            self.dio = DiscordIO(token, channel_id)
        super().__init__(*args, **kwargs)

    def display(self, **kwargs):  # pylint: disable=arguments-differ
        super().display(**kwargs)
        fmt = self.format_dict
        if fmt.get('bar_format', None):
            fmt['bar_format'] = fmt['bar_format'].replace(
                '<bar/>', '{bar:10u}').replace('{bar}', '{bar:10u}')
        self.dio.write(self.format_meter(**fmt))

    def clear(self, *args, **kwargs):
        super().clear(*args, **kwargs)
        if not self.disable:
            self.dio.write("")

    def close(self):
        if self.disable:
            return
        super().close()
        if not (self.leave or (self.leave is None and self.pos == 0)):
            self.dio.delete()


def tdrange(*args, **kwargs):
    return tqdm_discord(range(*args), **kwargs)


tqdm = tqdm_discord
trange = tdrange
