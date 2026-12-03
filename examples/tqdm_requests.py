"""An example of wrapping manual tqdm updates for `requests.get`.
See also: tqdm_wget.py.

Usage:
    tqdm_requests.py [options]

Options:
-h, --help
    Print this help message and exit
-u URL, --url URL  : string, optional
    The url to fetch.
    [default: https://cgi.cdcl.ml/matryoshka.zip]
-o FILE, --output FILE  : string, optional
    The local file path in which to save the url [default: /dev/null].
"""
from os import devnull

import requests
from docopt import docopt

from tqdm.auto import tqdm

opts = docopt(__doc__)

eg_link = opts['--url']
eg_file = eg_link.replace('/', ' ').split()[-1]
eg_out = opts['--output'].replace("/dev/null", devnull)


def fetch():
    """Returns the streamed response and the keyword arguments of its bar."""
    response = requests.get(eg_link, stream=True)
    return response, dict(
        unit='B', unit_scale=True, unit_divisor=1024, miniters=1,
        desc=eg_file, total=int(response.headers.get('content-length', 0)))


# manual updates
response, bar_kwargs = fetch()
with open(eg_out, "wb") as fout:
    with tqdm(**bar_kwargs) as pbar:
        for chunk in response.iter_content(chunk_size=4096):
            fout.write(chunk)
            pbar.update(len(chunk))

# simpler: wrap the output file's `write()`
response, bar_kwargs = fetch()
with tqdm.wrapattr(open(eg_out, "wb"), "write", **bar_kwargs) as fout:
    for chunk in response.iter_content(chunk_size=4096):
        fout.write(chunk)
