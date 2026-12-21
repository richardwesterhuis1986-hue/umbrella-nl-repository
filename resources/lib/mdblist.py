# -*- coding: utf-8 -*-
"""MDBList API client.

Uses the official list item endpoint with documented limit/offset paging.
The client deliberately does not silently stop at a small fixed item count.
"""
import json
from urllib.parse import quote

import requests

from resources.lib.log import warning

API_BASE = "https://api.mdblist.com"
DEFAULT_PAGE_SIZE = 200
MAX_PAGES = 100


class MDBListError(Exception):
    """Raised when MDBList cannot provide a usable response."""


class MDBListClient:
    def __init__(self, api_key, session=None):
        self.api_key = (api_key or "").strip()
        if not self.api_key:
            raise MDBListError("MDBList API-key ontbreekt.")
        self.session = session or requests.Session()

    def _request_json(self, path, params=None):
        query = dict(params or {})
        query["apikey"] = self.api_key
        try:
            response = self.session.get(
                API_BASE + path, params=query, timeout=(5, 25)
            )
            if response.status_code == 429:
                delay = response.headers.get("Retry-After", "onbekend")
                raise MDBListError(
                    "MDBList rate limit bereikt. Probeer over {} seconden opnieuw.".format(delay)
                )
            response.raise_for_status()
            return response.json(), response.headers
        except MDBListError:
            raise
        except requests.Timeout:
            raise MDBListError("MDBList reageert niet op tijd.")
        except requests.RequestException as exc:
            raise MDBListError("Verbindingsfout met MDBList: {}".format(exc))
        except ValueError:
            raise MDBListError("MDBList stuurde een ongeldig JSON-antwoord.")

    @staticmethod
    def _extract_array(payload, keys, description):
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in keys:
                value = payload.get(key)
                if isinstance(value, list):
                    return value
        raise MDBListError(
            "Onverwachte MDBList-structuur bij {}.".format(description)
        )

    def get_user_lists(self, username):
        username = (username or "").strip()
        if not username:
            raise MDBListError("MDBList gebruikersnaam ontbreekt.")
        payload, _ = self._request_json(
            "/lists/user/{}".format(quote(username, safe=""))
        )
        return self._extract_array(
            payload, ("lists", "results", "data", "items"), "gebruikerslijsten"
        )

    def get_list_items(self, list_id, page_size=DEFAULT_PAGE_SIZE):
        list_id = str(list_id).strip()
        if not list_id:
            raise MDBListError("MDBList lijst-ID ontbreekt.")
        page_size = min(max(int(page_size), 1), 1000)
        all_items = []
        seen = set()
        offset = 0

        for page_number in range(MAX_PAGES):
            payload, headers = self._request_json(
                "/lists/{}/items".format(quote(list_id, safe="")),
                {"limit": page_size, "offset": offset}
            )
            batch = self._extract_array(
                payload, ("items", "results", "data"), "lijstitems"
            )
            if not batch:
                return all_items

            for entry in batch:
                fingerprint = json.dumps(
                    entry, sort_keys=True, ensure_ascii=False
                )
                if fingerprint not in seen:
                    seen.add(fingerprint)
                    all_items.append(entry)

            offset += len(batch)
            has_more = str(headers.get("X-Has-More", "")).lower() == "true"

            # A short page is the end even when an intermediary strips headers.
            if len(batch) < page_size:
                return all_items

            # If the server explicitly says there is no more data, stop.
            if headers.get("X-Has-More") is not None and not has_more:
                return all_items

        warning(
            "MDBList pagination safety cap reached for list {} after {} pages".format(
                list_id, MAX_PAGES
            )
        )
        return all_items
