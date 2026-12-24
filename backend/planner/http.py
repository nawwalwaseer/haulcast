"""Calls the outside map and weather services.
If a service is busy, it waits a little and tries again.
"""

import logging
import time

import requests

log = logging.getLogger(__name__)

USER_AGENT = "truck-route-planner/1.0"
RETRY_DELAYS = (1, 2.5)


class UpstreamError(Exception):
    """A map or weather service failed. The message is safe to show to the user."""


def fetch_json(method: str, url: str, *, timeout: float = 20, **kwargs):
    """Call a service and return its data. Try up to 3 times if it is busy."""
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
