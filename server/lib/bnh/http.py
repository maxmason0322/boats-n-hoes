"""Tiny HTTP helper (stdlib only) with retries and a descriptive User-Agent."""
import json
import time
import urllib.error
import urllib.request

USER_AGENT = "boats-n-hoes-automation/1.0 (+https://github.com/maxmason0322/boats-n-hoes)"


class HTTPError(Exception):
    def __init__(self, status, url, body):
        super().__init__(f"HTTP {status} for {url}: {body[:300]}")
        self.status = status
        self.body = body


def request(url, method="GET", data=None, headers=None, timeout=60, retries=3):
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    if data is not None and not isinstance(data, bytes):
        data = json.dumps(data).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            last = HTTPError(e.code, url, body)
            if e.code < 500 and e.code != 429:
                raise last
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise last


def get_json(url, **kw):
    return json.loads(request(url, **kw))
