"""Хранилище данных: загрузка, перенос со старых форматов, схема."""
from __future__ import annotations

import secrets
import time

from homeassistant.helpers.storage import Store


class KorobkiStore(Store):
    """Хранилище, которое принимает данные любой прежней версии (старое дерево 0.3.0 и новые записи).

    Преобразование в плоские записи делает migrate(), здесь данные отдаются как есть.
    """

    async def _async_migrate_func(self, old_major_version, old_minor_version, old_data):
        return old_data


def ensure_schema(data: dict) -> dict:
    """Добавляет поля, появившиеся позже (журнал, конфликты, устройства). Безопасно вызывать повторно."""
    data.setdefault("rev", 0)
    data.setdefault("recs", {})
    data.setdefault("log", [])
    data.setdefault("conflicts", [])
    data.setdefault("devices", {})
    data.setdefault("purged", 0)   # момент последней уборки отметок об удалении (мс); см. gc.purge_tombstones
    return data


def migrate(data: dict) -> dict:
    """Старый формат (дерево root + settings) превращается в плоский список записей.

    Обход итеративный (глубокое дерево не вызывает переполнения стека). Элементы, которые не являются объектами,
    пропускаются. Повторяющийся id в старом дереве не перезаписывает первую запись: второй экземпляр получает новый id,
    а в журнал пишется, что было переименовано.
    """
    if "recs" in data:
        return ensure_schema(data)
    now = int(time.time() * 1000)
    recs: dict[str, dict] = {}
    seq = [0]
    renamed: list[dict] = []

    def rec(rid, parent, typ, **kw):
        seq[0] += 1
        r = {
            "id": rid, "p": parent, "t": typ, "n": "", "c": None, "q": None, "tg": [],
            "note": "", "ph": [], "o": now * 1000 + seq[0], "qr": "", "base": "",
            "u": now, "d": False, "r": 1,
        }
        r.update(kw)
        recs[rid] = r

    def unique(rid: str) -> str:
        """Занятый id заменяется новым; замена фиксируется для журнала, старая запись не трогается."""
        if rid not in recs:
            return rid
        fresh = "d" + secrets.token_hex(6)
        renamed.append({"was": rid[:40], "now": fresh})
        return fresh

    # служебные записи первыми: их id фиксированы и не переименовываются
    st = data.get("settings") if isinstance(data.get("settings"), dict) else {}
    root = data.get("root") if isinstance(data.get("root"), dict) else None
    if root is not None or st:
        rec("settings", None, "settings", qr=str(st.get("qr", "app")), base=str(st.get("base", "")))

    # дерево обходим стеком: (узел, id родителя); корень получает служебный id «root» первым
    if root is not None:
        stack: list[tuple[dict, str | None]] = [(root, None)]
        while stack:
            n, parent = stack.pop()
            rid = "root" if parent is None else unique(str(n.get("id")))
            rec(
                rid, parent, n.get("t", "box") if isinstance(n.get("t"), str) else "box", n=str(n.get("n", "")),
                c=n.get("c") if isinstance(n.get("c"), str) else None,
                q=n.get("q") if n.get("t") == "item" else None,
                tg=[x for x in (n.get("tg") or []) if isinstance(x, str)] if isinstance(n.get("tg"), list) else [],
                note=str(n.get("note") or ""),
                ph=[x for x in (n.get("ph") or []) if isinstance(x, str)] if isinstance(n.get("ph"), list) else [],
            )
            kids = n.get("ch")
            if isinstance(kids, list):
                for ch in reversed(kids):   # в обратном порядке, чтобы стек отдавал детей по порядку (первый — первым)
                    if isinstance(ch, dict):
                        stack.append((ch, rid))

    # категории после дерева: при совпадении id уступают дереву (переименовываются)
    for c in st.get("cats") if isinstance(st.get("cats"), list) else []:
        if isinstance(c, dict):
            rec(unique(str(c.get("id"))), None, "cat", n=str(c.get("n", "")), c=c.get("c"))

    out = ensure_schema({"rev": 1 if recs else 0, "recs": recs})
    if renamed:
        out["log"].append({
            "t": now, "dev": "server", "lb": "перенос", "sent": 0, "acc": 0, "same": 0, "ign": 0, "rej": 0,
            "con": 0, "fix": 0, "clk": 0, "pull": 0, "rev": out["rev"], "ren": renamed[:50], "nren": len(renamed),
        })
    return out
