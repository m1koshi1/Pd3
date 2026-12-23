"""Объединение записей командной брони (по месту на запись) в одну бронь для показа."""
from collections import OrderedDict


def group_bookings(items):
    groups = OrderedDict()
    for b in items:
        g = groups.setdefault(b.group, {
            'group': b.group, 'seats': [], 'zone': b.seat.room.zone, 'kind': b.kind, 'start': b.start, 'end': b.end,
            'status': b.status, 'hours': round((b.end - b.start).total_seconds() / 3600, 1), 'status_label': b.get_status_display(), 'total': 0, 'first': b,
        })
        g['seats'].append(b.seat.number)
        g['total'] += b.price
    return list(groups.values())
