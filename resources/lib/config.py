# -*- coding: utf-8 -*-
"""Centralized add-on settings access."""
import xbmcaddon
_ADDON = xbmcaddon.Addon()

def get(name, default=""):
    value = _ADDON.getSetting(name)
    return value if value != "" else default

def get_int(name, default=0):
    try:
        value = _ADDON.getSetting(name)
        return int(value) if value != "" else default
    except (TypeError, ValueError):
        return default

def get_bool(name, default=False):
    value = _ADDON.getSetting(name)
    if value == "":
        return default
    return value.lower() == "true"
