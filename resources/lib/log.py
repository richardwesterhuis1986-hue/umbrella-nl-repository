# -*- coding: utf-8 -*-
"""Logging helpers."""
import xbmc
import xbmcaddon

_ADDON = xbmcaddon.Addon()
_PREFIX = "[Project Nova]"

def info(message):
    xbmc.log("{} {}".format(_PREFIX, message), xbmc.LOGINFO)

def warning(message):
    xbmc.log("{} {}".format(_PREFIX, message), xbmc.LOGWARNING)

def error(message):
    xbmc.log("{} {}".format(_PREFIX, message), xbmc.LOGERROR)

def debug(message):
    if _ADDON.getSetting("enable_debug").lower() == "true":
        xbmc.log("{} {}".format(_PREFIX, message), xbmc.LOGDEBUG)
