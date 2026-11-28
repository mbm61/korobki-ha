"""Состояние интеграции. Пока запись (config entry) выгружена, HTTP-обработчики отвечают 503, а не падают с KeyError.

HTTP-view нельзя снять с регистрации в Home Assistant, поэтому они регистрируются один раз и читают состояние
на каждый запрос. Декоратор require_loaded проверяет, что данные загружены.
"""
from __future__ import annotations

import functools
from typing import Any, Callable

from homeassistant.core import HomeAssistant

from .const import DOMAIN


def is_loaded(hass: HomeAssistant) -> bool:
    """Данные интеграции загружены (запись настроена и не выгружена)."""
    st = hass.data.get(DOMAIN)
    return isinstance(st, dict) and "data" in st


def require_loaded(method: Callable[..., Any]) -> Callable[..., Any]:
    """Декоратор для методов HTTP-view: без загруженной интеграции отвечает 503."""

    @functools.wraps(method)
    async def wrapper(self, request, *args, **kwargs):  # noqa: ANN001 — сигнатура как у обработчиков view
        if not is_loaded(self._hass):
            return self.json_message("Интеграция «Коробки» выключена или перезагружается", 503)
        return await method(self, request, *args, **kwargs)

    return wrapper
