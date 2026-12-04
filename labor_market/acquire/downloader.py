import logging
from pathlib import Path

import requests
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

log = logging.getLogger(__name__)


def _worth_retrying(exc: BaseException) -> bool:
    """Retry network trouble and server errors, not refusals like 403 or 404."""
    response = getattr(exc, "response", None)
    if isinstance(exc, requests.HTTPError) and response is not None:
        return response.status_code >= 500
    return isinstance(exc, requests.RequestException)


def download(
    url: str,
    dest,
    *,
    user_agent: str,
    force: bool = False,
    retries: int = 4,
) -> Path:
    """Download url to dest, reusing dest if it already exists.

    On failure, raises RuntimeError saying exactly where to save the file by hand.
    """
    dest = Path(dest)
    # Signed links carry a temporary token after "?"; never log or show it.
    shown_url, _, query = url.partition("?")
    if dest.exists() and not force:
        log.info("using saved copy: %s", dest.name)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)

    @retry(
        stop=stop_after_attempt(retries),
        wait=wait_exponential(multiplier=1, max=30),
        retry=retry_if_exception(_worth_retrying),
        reraise=True,
    )
    def _fetch() -> bytes:
        log.info("downloading %s", shown_url)
        resp = requests.get(url, headers={"User-Agent": user_agent}, timeout=120)
        resp.raise_for_status()
        return resp.content

    try:
        content = _fetch()
    except requests.RequestException as exc:
        hint = ""
        response = getattr(exc, "response", None)
        if response is not None and response.status_code == 403:
            hint = (
                " The site refused the request. BLS does this when the contact email "
                "in settings.toml is missing."
            )
        detail = str(exc).replace(query, "<signed link>") if query else str(exc)
        error = RuntimeError(
            f"Could not download {shown_url} ({detail}).{hint} You can also download it in "
            f"a browser and save it as {dest}, then run again."
        )
        if query:  # the original exception text would carry the token
            raise error from None
        raise error from exc

    tmp = dest.with_suffix(dest.suffix + ".part")
    tmp.write_bytes(content)
    tmp.replace(dest)  # atomic: no partial file if something fails
    log.info("saved %s (%d bytes)", dest.name, len(content))
    return dest
