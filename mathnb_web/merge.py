"""Three-way document merge by stable identity; conflicting edits stay explicit.

This is conservative document merging, not a CRDT protocol. A known on-disk
snapshot is the base. Independent block/object edits and disjoint prose edits
can merge; overlapping edits and incompatible moves must be reviewed.
"""

from __future__ import annotations

import difflib

from .service_errors import Conflict

MISSING = object()


def merge_text(base: str, local: str, remote: str) -> str:
    edits = []
    for value in (local, remote):
        matcher = difflib.SequenceMatcher(None, base, value, autojunk=False)
        for kind, start, end, new_start, new_end in matcher.get_opcodes():
            if kind != "equal":
                edit = (start, end, value[new_start:new_end])
                if edit not in edits:
                    edits.append(edit)
    for index, a in enumerate(edits):
        for b in edits[index + 1 :]:
            both_insert = a[0] == a[1] == b[0] == b[1]
            overlap = max(a[0], b[0]) < min(a[1], b[1])
            insert_inside = (
                a[0] == a[1]
                and b[0] < a[0] < b[1]
                or b[0] == b[1]
                and a[0] < b[0] < a[1]
            )
            if both_insert or overlap or insert_inside:
                raise Conflict("同一段文字存在重叠编辑，已保留本地草稿，请人工合并。")
    result = base
    for start, end, value in sorted(edits, reverse=True):
        result = result[:start] + value + result[end:]
    return result


def merge_sequence(base, local, remote, path):
    def mapping(items):
        if any(
            not isinstance(item, dict) or not isinstance(item.get("id"), str)
            for item in items
        ):
            raise Conflict("无法合并没有稳定 ID 的对象。")
        result = {item["id"]: item for item in items}
        if len(result) != len(items):
            raise Conflict("对象 ID 重复，不能合并。")
        return result

    base_map, local_map, remote_map = map(mapping, (base, local, remote))
    merged = {}
    for key in base_map.keys() | local_map.keys() | remote_map.keys():
        value = merge_value(
            base_map.get(key, MISSING),
            local_map.get(key, MISSING),
            remote_map.get(key, MISSING),
            path + (key,),
        )
        if value is not MISSING:
            merged[key] = value
    common = set(base_map) & set(local_map) & set(remote_map) & set(merged)
    base_order = [item["id"] for item in base if item["id"] in common]
    local_order = [item["id"] for item in local if item["id"] in common]
    remote_order = [item["id"] for item in remote if item["id"] in common]
    if (
        local_order != base_order
        and remote_order != base_order
        and local_order != remote_order
    ):
        raise Conflict("两个客户端同时更改了对象顺序，请人工合并。")
    primary, secondary = (
        (local, remote) if local_order != base_order else (remote, local)
    )
    order = [item["id"] for item in primary if item["id"] in merged]
    for index, item in enumerate(secondary):
        key = item["id"]
        if key not in merged or key in order:
            continue
        previous = next(
            (p["id"] for p in reversed(secondary[:index]) if p["id"] in order), None
        )
        if previous is not None:
            order.insert(order.index(previous) + 1, key)
        else:
            order.insert(0, key)
    return [merged[key] for key in order]


def merge_value(base, local, remote, path=()):
    if local == base:
        return remote
    if remote == base or local == remote:
        return local
    if all(isinstance(value, dict) for value in (base, local, remote)):
        result = {}
        for key in base.keys() | local.keys() | remote.keys():
            value = merge_value(
                base.get(key, MISSING),
                local.get(key, MISSING),
                remote.get(key, MISSING),
                path + (key,),
            )
            if value is not MISSING:
                result[key] = value
        return result
    if (
        all(isinstance(value, list) for value in (base, local, remote))
        and path
        and path[-1] in ("blocks", "strokes", "objects")
    ):
        return merge_sequence(base, local, remote, path)
    if (
        all(isinstance(value, str) for value in (base, local, remote))
        and path
        and path[-1] == "body"
    ):
        return merge_text(base, local, remote)
    raise Conflict("同一对象存在冲突修改，已保留本地草稿，请人工合并。")


def merge_document(base, local, remote):
    fields = ("blocks", "assets", "settings")
    result = dict(remote)
    for key in fields:
        result[key] = merge_value(
            base.get(key, {}), local.get(key, {}), remote.get(key, {}), (key,)
        )
    return result
