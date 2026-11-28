"""Коробки: учёт вещей (дом -> кладовки -> коробки -> вещи) в Home Assistant.

Что делает интеграция:
- хранит записи (каждая вещь, коробка, категория отдельно) в .storage/korobki;
- синхронизирует их с устройствами через POST /api/korobki/sync (работает и после офлайна),
  находит конфликты одновременных правок, ведёт журнал синхронизации и проверяет целостность дерева;
- чистит корзину (30 дней) и лишние фото, отвечает на вопрос «где лежит ...» (голос и сервис korobki.find);
- хранит фото в <config>/korobki_photos и отдаёт их через /api/korobki/photo;
- добавляет в боковое меню панель «Коробки» и отдаёт устанавливаемое приложение /korobki_app/.

Устройство модулей: const (константы), storage (хранилище), model (проверка и слияние записей),
views_sync, views_photo, views_app (HTTP), gc (уборка), backup (копии по расписанию), voice (голосовой поиск),
state (состояние загружено или нет), config_flow (добавление через интерфейс).

Подключение: Настройки → Устройства и службы → Добавить интеграцию → «Коробки».
Способ через configuration.yaml (строка  korobki:  ) устарел: при запуске он один раз переносит настройку
в запись интеграции и показывает уведомление. После этого строку из configuration.yaml можно убрать.

Удаление интеграции из интерфейса снимает панель, HTTP-обработчики отвечают 503 и останавливает расписания.
Данные (.storage/korobki), фото (korobki_photos) и копии (korobki_backups) на диске НЕ удаляются.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from homeassistant import config_entries
from homeassistant.components import frontend, panel_custom
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PANEL_URL_PATH, STATIC_URL, STORAGE_VERSION
from .backup import BackupView, async_setup_backup
from .gc import CleanupView, StatsView, async_setup_gc
from .model import normalize
from .storage import KorobkiStore, migrate
from .views_app import AppView, PanelJsView
from .views_photo import PhotoCollectionView, PhotoThumbView, PhotoView
from .views_sync import ConflictView, LogView, SyncView
from .voice import async_setup_voice

_LOGGER = logging.getLogger(__name__)

# HTTP-view регистрируются один раз за время жизни Home Assistant: снять их нельзя, поэтому отметка в hass.data
VIEWS_KEY = "korobki_views"

# YAML-схема остаётся: строка «korobki:» (без параметров) запускает перенос в запись интеграции
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Старый способ запуска из configuration.yaml: передаём настройку в импорт. Сама работа идёт в async_setup_entry."""
    if DOMAIN in config:   # строка «korobki:» без параметров даёт None, поэтому проверяем наличие ключа
        hass.async_create_task(
            hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_IMPORT}, data={})
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry) -> bool:
    """Запуск по записи интеграции: хранилище, views, панель, уборка, копии, голос."""
    store = KorobkiStore(hass, STORAGE_VERSION, DOMAIN)
    data = migrate(await store.async_load() or {})
    # при каждом запуске чистим данные: недопустимые id, цвета, ссылки (старые версии, ручная правка файла)
    def _bump() -> int:
        data["rev"] += 1
        return data["rev"]

    startup_fixes = normalize(data, int(time.time() * 1000), _bump) if data["rev"] else []
    if startup_fixes:
        _LOGGER.warning("Коробки: при запуске исправлено записей: %d", len(startup_fixes))
    if data["rev"] and ("migrated" not in data or startup_fixes):
        await store.async_save(data)

    photo_dir = Path(hass.config.path("korobki_photos"))
    await hass.async_add_executor_job(lambda: photo_dir.mkdir(parents=True, exist_ok=True))

    # версия берётся из manifest.json: одна правка там обновляет и кэш панели, и проверку в панели
    base = Path(__file__).parent
    manifest = json.loads(await hass.async_add_executor_job((base / "manifest.json").read_text, "utf-8"))
    version = str(manifest.get("version", "0"))

    hass.data[DOMAIN] = {"store": store, "data": data, "photo_dir": photo_dir, "version": version}

    if not hass.data.get(VIEWS_KEY):
        for view in (
            SyncView(hass), LogView(hass), ConflictView(hass), StatsView(hass), CleanupView(hass), BackupView(hass),
            PhotoCollectionView(hass, photo_dir), PhotoView(hass, photo_dir), PhotoThumbView(hass, photo_dir),
            AppView(hass, base / "app"), PanelJsView(hass, base / "frontend" / "korobki-panel.js", version),
        ):
            hass.http.register_view(view)
        hass.data[VIEWS_KEY] = True

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name="korobki-panel",
        frontend_url_path=PANEL_URL_PATH,
        module_url=f"{STATIC_URL}?v={version}",
        sidebar_title="Коробки",
        sidebar_icon="mdi:package-variant-closed",
        require_admin=False,
    )
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False))
    _LOGGER.debug("Коробки: панель зарегистрирована")

    for stop in (await async_setup_gc(hass), await async_setup_backup(hass), await async_setup_voice(hass)):
        if callable(stop):
            entry.async_on_unload(stop)
    return True


async def async_unload_entry(hass: HomeAssistant, entry) -> bool:
    """Выгрузка: сначала убираем состояние (view начнут отвечать 503), сохраняем данные.
    Панель и расписания снимает entry.async_on_unload. Файлы на диске не трогаем."""
    st = hass.data.pop(DOMAIN, None)
    if st:
        await st["store"].async_save(st["data"])
    return True
