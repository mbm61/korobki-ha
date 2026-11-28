"""Добавление «Коробок» через интерфейс Home Assistant.

Интеграция одна на установку (single instance): данные общие, вторая запись дала бы два хранилища и два набора фото.
Шаг user без полей: нажали «Добавить» — запись создана. Импорт из configuration.yaml создаёт ту же запись один раз.
"""
from __future__ import annotations

from typing import Any

from homeassistant import config_entries
from homeassistant.components import persistent_notification

from .const import DOMAIN

NOTIFY_YAML = "korobki_yaml_deprecated"


class KorobkiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Настройка «Коробок» из интерфейса."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Шаг подтверждения: полей нет, нужно только нажать «Добавить»."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        if user_input is not None:
            return self.async_create_entry(title="Коробки", data={})
        return self.async_show_form(step_id="user")

    async def async_step_import(self, import_data: dict[str, Any] | None = None):
        """Перенос из configuration.yaml. Если запись уже есть, ничего не делаем."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        persistent_notification.async_create(
            self.hass,
            "Коробки перенесены в настройки интеграции (Настройки → Устройства и службы). "
            "Строку «korobki:» в configuration.yaml можно убрать.",
            title="Коробки: настройка перенесена", notification_id=NOTIFY_YAML,
        )
        return self.async_create_entry(title="Коробки (из configuration.yaml)", data={"imported": True})
