"""Seed compatible tools and calibrated synthetic curves."""
from math import exp
from random import Random


def seed(conn):
    conn.execute("INSERT INTO garden_tools VALUES ('TOOL-MINT','薄荷社区修枝器','PORT-NEW'),"
                 "('TOOL-OLD','薄荷旧工具架','PORT-OLD') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO tool_packs VALUES ('PACK-MINT','PORT-NEW',15,48,32) ON CONFLICT DO NOTHING")
    rng = Random(8843)
    data = []
    for profile in range(18):
        ambient, rise = rng.uniform(18, 27), rng.uniform(11, 23)
        for tick in (0, 5, 10, 15, 20, 30, 45):
            expected = exp(-tick * .075) + rng.uniform(-.014, .014)
            data.append((f"COOL-{profile:02}-{tick:02}", tick, ambient, rise, expected))
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO rest_history VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", data)
