"""This file talks to the outside map and weather services.
If a service is busy, it waits a little and asks again.
"""

import logging
import time

import requests

log = logging.getLogger(__name__)

USER_AGENT = "truck-route-planner/1.0"
RETRY_DELAYS = (1, 2.5)


class UpstreamError(Exception):
    """We use this error when an outside service does not work.
    The user can see this message, so it has no private details.
    """


def fetch_json(method: str, url: str, *, timeout: float = 20, **kwargs):
    """Ask a service for data and give the answer back.
    If it is busy, try again. After 3 tries, stop and show an error.
    """
    host = url.split("/")[2]
    for delay in (*RETRY_DELAYS, None):
        try:
            response = requests.request(
                method, url, timeout=timeout, headers={"User-Agent": USER_AGENT}, **kwargs
            )
            if response.status_code != 429 and response.status_code < 500:
                return response.json()
            problem = f"status {response.status_code}"
        except (requests.RequestException, ValueError) as error:
            problem = repr(error)
        log.warning("%s failed: %s", host, problem)
        if delay:
            time.sleep(delay)
    raise UpstreamError(f"{host} is busy")
