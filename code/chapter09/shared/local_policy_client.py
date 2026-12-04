"""Retry only a connection timeout, before any model response or action exists."""
import time
import requests


class LocalPolicyClient:
    def __init__(self, session, endpoint):
        self.session = session
        self.url = endpoint.rstrip('/') + '/predict'
        self.connection_retries = 0

    def predict(self, payload):
        for attempt in range(2):
            try:
                return self.session.post(self.url, json=payload, timeout=(5, 120))
            except requests.ConnectTimeout:
                if attempt == 1:
                    raise
                self.connection_retries += 1
                time.sleep(0.25)
        # Read timeouts and HTTP errors are deliberately not retried here.
