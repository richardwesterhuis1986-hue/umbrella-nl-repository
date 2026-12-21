# -*- coding: utf-8 -*-
"""Kodi plugin navigation and request routing."""
from urllib.parse import parse_qs, urlencode
import sys
import xbmcaddon
import xbmcgui
import xbmcplugin
from resources.lib.log import error

ADDON = xbmcaddon.Addon()
HANDLE = int(sys.argv[1])
BASE_URL = sys.argv[0]

def _url(action, **params):
    return BASE_URL + "?" + urlencode({"action": action, **params})

def _finish(category=None):
    if category:
        xbmcplugin.setPluginCategory(HANDLE, category)
    xbmcplugin.endOfDirectory(HANDLE, succeeded=True, cacheToDisc=False)

def _directory(label, action, **params):
    item = xbmcgui.ListItem(label=label)
    xbmcplugin.addDirectoryItem(HANDLE, _url(action, **params), item, True)

def _message(title, message):
    item = xbmcgui.ListItem(label=message)
    xbmcplugin.addDirectoryItem(HANDLE, "", item, False)
    _finish(title)

def show_home():
    xbmcplugin.setPluginCategory(HANDLE, "Project Nova")
    for label, action in [
        ("Films", "movies"), ("Series", "shows"),
        ("Mijn MDBList-lijsten", "mdblist"),
        ("Real-Debrid", "realdebrid"), ("Instellingen", "settings")
    ]:
        _directory(label, action)
    _finish()

def show_mdblist():
    from resources.lib.mdblist import MDBListClient, MDBListError
    from resources.lib.config import get, get_int
    username, api_key = get("mdblist_user").strip(), get("mdblist_api_key").strip()
    if not username or not api_key:
        _message("MDBList", "Vul je MDBList gebruikersnaam en API-key in bij Instellingen.")
        return
    try:
        lists = MDBListClient(api_key, cache_seconds=max(0, get_int("mdblist_cache_hours", 24)) * 3600).get_user_lists(username)
        if not lists:
            _message("MDBList", "Geen lijsten gevonden.")
            return
        for entry in lists:
            title = entry.get("name") or entry.get("title") or "Naamloze lijst"
            list_id = entry.get("id")
            if list_id is not None:
                _directory(title, "mdblist_items", list_id=list_id)
        _finish("MDBList")
    except MDBListError as exc:
        error("MDBList error: {}".format(exc))
        _message("MDBList", str(exc))

def show_mdblist_items(list_id):
    from resources.lib.mdblist import MDBListClient, MDBListError
    from resources.lib.config import get, get_int
    try:
        api_key = get("mdblist_api_key").strip()
        cache_seconds = max(0, get_int("mdblist_cache_hours", 24)) * 3600
        items = MDBListClient(api_key, cache_seconds=cache_seconds).get_list_items(list_id)
        if not items:
            _message("MDBList", "Deze lijst bevat geen items.")
            return
        for entry in items:
            title = entry.get("title") or entry.get("name") or "Onbekende titel"
            year = entry.get("year")
            kind = entry.get("mediatype") or entry.get("type") or ""
            label = "{}{}".format(title, " ({})".format(year) if year else "")
            if kind:
                label = "[{}] {}".format(kind.title(), label)
            item = xbmcgui.ListItem(label=label)
            item.setProperty("IsPlayable", "false")
            xbmcplugin.addDirectoryItem(HANDLE, "", item, False)
        _finish("MDBList")
    except MDBListError as exc:
        error("MDBList items error: {}".format(exc))
        _message("MDBList", str(exc))

def dispatch():
    query = parse_qs(sys.argv[2][1:]) if len(sys.argv) > 2 and sys.argv[2].startswith("?") else {}
    action = query.get("action", ["home"])[0]
    try:
        if action == "home":
            show_home()
        elif action == "settings":
            ADDON.openSettings()
            _finish()
        elif action == "mdblist":
            show_mdblist()
        elif action == "mdblist_items":
            show_mdblist_items(query.get("list_id", [""])[0])
        elif action == "movies":
            _message("Films", "Filmcatalogus wordt in een volgende fase gekoppeld.")
        elif action == "shows":
            _message("Series", "Seriecatalogus wordt in een volgende fase gekoppeld.")
        elif action == "realdebrid":
            _message("Real-Debrid", "Accountkoppeling volgt in een volgende fase.")
        else:
            show_home()
    except Exception as exc:
        error("Unhandled plugin error: {}".format(exc))
        xbmcgui.Dialog().notification("Project Nova", "Er is een onverwachte fout opgetreden.", xbmcgui.NOTIFICATION_ERROR, 5000)
        _finish()
