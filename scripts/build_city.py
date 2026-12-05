#!/usr/bin/env python3
import hashlib
import json
import math
import os
import re
import signal
import sys
import time
import urllib.parse
import urllib.request
from datetime import date

ENDPOINT = "https://overpass-api.de/api/interpreter"
AGENT = "TraceApp/1.0 (personal)"
SOURCE = "© OpenStreetMap contributors (ODbL)"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CITIES = [
    ("shenzhen", "深圳", "Shenzhen", (22.38, 113.76, 22.87, 114.66)),
    ("hongkong", "香港", "Hong Kong", (22.19, 113.83, 22.56, 114.43)),
    ("macau", "澳门", "Macau", (22.10, 113.52, 22.23, 113.61)),
    ("guangzhou", "广州", "Guangzhou", (22.95, 113.10, 23.45, 113.70)),
    ("foshan", "佛山", "Foshan", (22.80, 112.85, 23.30, 113.25)),
    ("dongguan", "东莞", "Dongguan", (22.85, 113.60, 23.10, 114.00)),
    ("zhuhai", "珠海", "Zhuhai", (22.05, 113.45, 22.40, 113.65)),
    ("beijing", "北京", "Beijing", (39.65, 116.05, 40.25, 116.75)),
    ("shanghai", "上海", "Shanghai", (30.85, 121.10, 31.45, 121.90)),
    ("tianjin", "天津", "Tianjin", (38.95, 117.00, 39.30, 117.55)),
    ("chongqing", "重庆", "Chongqing", (29.35, 106.35, 29.85, 106.85)),
    ("chengdu", "成都", "Chengdu", (30.45, 103.85, 30.85, 104.30)),
    ("wuhan", "武汉", "Wuhan", (30.35, 114.00, 30.80, 114.60)),
    ("hangzhou", "杭州", "Hangzhou", (30.10, 119.95, 30.45, 120.45)),
    ("nanjing", "南京", "Nanjing", (31.85, 118.55, 32.25, 119.00)),
    ("xian", "西安", "Xi'an", (34.10, 108.75, 34.45, 109.15)),
    ("zhengzhou", "郑州", "Zhengzhou", (34.60, 113.40, 34.90, 113.90)),
    ("changsha", "长沙", "Changsha", (28.05, 112.80, 28.40, 113.15)),
    ("suzhou", "苏州", "Suzhou", (31.15, 120.40, 31.45, 120.90)),
    ("qingdao", "青岛", "Qingdao", (36.00, 120.20, 36.40, 120.60)),
    ("shenyang", "沈阳", "Shenyang", (41.65, 123.20, 41.95, 123.65)),
    ("dalian", "大连", "Dalian", (38.80, 121.45, 39.10, 121.80)),
    ("ningbo", "宁波", "Ningbo", (29.75, 121.40, 30.00, 121.80)),
    ("hefei", "合肥", "Hefei", (31.65, 117.10, 31.95, 117.45)),
    ("kunming", "昆明", "Kunming", (24.85, 102.55, 25.20, 102.95)),
    ("nanning", "南宁", "Nanning", (22.70, 108.15, 22.95, 108.55)),
    ("fuzhou", "福州", "Fuzhou", (25.90, 119.15, 26.20, 119.45)),
    ("xiamen", "厦门", "Xiamen", (24.40, 117.85, 24.75, 118.30)),
    ("nanchang", "南昌", "Nanchang", (28.55, 115.75, 28.80, 116.05)),
    ("jinan", "济南", "Jinan", (36.55, 116.80, 36.80, 117.25)),
    ("harbin", "哈尔滨", "Harbin", (45.60, 126.45, 45.90, 126.85)),
    ("changchun", "长春", "Changchun", (43.75, 125.15, 44.00, 125.50)),
    ("shijiazhuang", "石家庄", "Shijiazhuang", (37.95, 114.35, 38.20, 114.70)),
    ("guiyang", "贵阳", "Guiyang", (26.40, 106.55, 26.75, 106.85)),
    ("wuxi", "无锡", "Wuxi", (31.40, 120.15, 31.75, 120.50)),
    ("changzhou", "常州", "Changzhou", (31.65, 119.80, 31.90, 120.10)),
    ("wenzhou", "温州", "Wenzhou", (27.90, 120.55, 28.15, 120.85)),
    ("urumqi", "乌鲁木齐", "Urumqi", (43.70, 87.45, 43.95, 87.75)),
    ("lanzhou", "兰州", "Lanzhou", (35.95, 103.60, 36.15, 104.00)),
    ("taiyuan", "太原", "Taiyuan", (37.70, 112.40, 38.00, 112.70)),
    ("hohhot", "呼和浩特", "Hohhot", (40.70, 111.55, 40.90, 111.85)),
]

CLASSES = {
    "motorway": "road", "motorway_link": "road", "trunk": "road", "trunk_link": "road",
    "primary": "road", "primary_link": "road", "secondary": "road", "secondary_link": "road",
    "tertiary": "road", "tertiary_link": "road", "unclassified": "road", "residential": "road",
    "service": "road", "living_street": "road", "cycleway": "path", "footway": "path",
    "path": "path", "pedestrian": "path", "track": "path",
}


def on_alarm(signum, frame):
    raise TimeoutError("overpass request took too long")


signal.signal(signal.SIGALRM, on_alarm)


def query(text):
    body = urllib.parse.urlencode({"data": text}).encode()
    for attempt in range(4):
        try:
            signal.alarm(200)
            request = urllib.request.Request(ENDPOINT, data=body, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=150) as response:
                result = json.loads(response.read().decode())["elements"]
            signal.alarm(0)
            return result
        except Exception as error:
            signal.alarm(0)
            print("  overpass retry", attempt + 1, error, flush=True)
            time.sleep(20 + 7 * attempt)
    return None


def bbox_text(bbox):
    return "(%s,%s,%s,%s)" % bbox


def distance(a, b, cos_lat):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * cos_lat) * 111195


def length(points, cos_lat):
    return sum(distance(a, b, cos_lat) for a, b in zip(points, points[1:]))


def build_tunnels(elements, cos_lat):
    ways = []
    for item in elements:
        tags = item.get("tags", {})
        highway = tags.get("highway")
        if tags.get("tunnel") not in ("yes", "covered", "passage") or highway not in CLASSES:
            continue
        geometry = [(round(p["lat"], 6), round(p["lon"], 6)) for p in item.get("geometry", [])]
        if len(geometry) < 2:
            continue
        ways.append({"name": tags.get("name") or tags.get("name:zh") or "", "kind": CLASSES[highway],
                     "oneway": tags.get("oneway") == "yes", "g": geometry})
    merged = True
    while merged:
        merged = False
        for i in range(len(ways)):
            a = ways[i]
            if a is None:
                continue
            for j in range(len(ways)):
                b = ways[j]
                if i == j or b is None or a["kind"] != b["kind"]:
                    continue
                if distance(a["g"][-1], b["g"][0], cos_lat) < 3:
                    a["g"] = a["g"] + b["g"][1:]
                    a["name"] = a["name"] or b["name"]
                    a["oneway"] = a["oneway"] and b["oneway"]
                    ways[j] = None
                    merged = True
                elif not a["oneway"] and not b["oneway"] and distance(a["g"][-1], b["g"][-1], cos_lat) < 3:
                    a["g"] = a["g"] + b["g"][::-1][1:]
                    a["name"] = a["name"] or b["name"]
                    ways[j] = None
                    merged = True
        ways = [w for w in ways if w]
    out = []
    for way in ways:
        meters = length(way["g"], cos_lat)
        if meters < 60:
            continue
        out.append({"n": way["name"], "k": way["kind"], "o": way["oneway"], "m": round(meters),
                    "c": [c for p in way["g"] for c in p]})
    out.sort(key=lambda x: -x["m"])
    return out


def build_signals(elements):
    points = sorted({(round(e["lat"], 5), round(e["lon"], 5)) for e in elements if "lat" in e})
    return [c for p in points for c in p]


def simplify(points, tolerance, cos_lat):
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        ax, ay = points[lo][1] * cos_lat * 111195, points[lo][0] * 111195
        bx, by = points[hi][1] * cos_lat * 111195, points[hi][0] * 111195
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        worst, index = 0.0, -1
        for k in range(lo + 1, hi):
            px, py = points[k][1] * cos_lat * 111195, points[k][0] * 111195
            d = math.hypot(px - ax, py - ay) if norm == 0 else abs(dx * (ay - py) - (ax - px) * dy) / norm
            if d > worst:
                worst, index = d, k
        if worst > tolerance and index > 0:
            keep[index] = True
            stack.append((lo, index))
            stack.append((index, hi))
    return [p for p, k in zip(points, keep) if k]


def project(point, shape, cumulative, cos_lat):
    best = (1e18, 0.0)
    for i in range(len(shape) - 1):
        ax, ay = shape[i][1] * cos_lat * 111195, shape[i][0] * 111195
        bx, by = shape[i + 1][1] * cos_lat * 111195, shape[i + 1][0] * 111195
        px, py = point[1] * cos_lat * 111195, point[0] * 111195
        dx, dy = bx - ax, by - ay
        sq = dx * dx + dy * dy
        f = 0.0 if sq == 0 else min(1.0, max(0.0, ((px - ax) * dx + (py - ay) * dy) / sq))
        d = math.hypot(px - (ax + dx * f), py - (ay + dy * f))
        if d < best[0]:
            best = (d, cumulative[i] + math.sqrt(sq) * f)
    return best


def stitch(way_geometries, cos_lat):
    chains = []
    current = []
    for geometry in way_geometries:
        if not current:
            current = list(geometry)
            continue
        end = current[-1]
        if distance(end, geometry[0], cos_lat) <= distance(end, geometry[-1], cos_lat):
            ordered = list(geometry)
        else:
            ordered = list(reversed(geometry))
        if distance(end, ordered[0], cos_lat) > 300:
            chains.append(current)
            current = list(ordered)
        else:
            current.extend(ordered)
    if current:
        chains.append(current)
    return max(chains, key=lambda c: length(c, cos_lat)) if chains else []


def build_metro(elements, cos_lat, name_cn):
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    candidates = {}
    for rel in elements:
        if rel["type"] != "relation":
            continue
        tags = rel.get("tags", {})
        ref = tags.get("ref") or tags.get("name") or str(rel["id"])
        network = tags.get("network", "")
        stops = []
        seen = set()
        for member in rel.get("members", []):
            if member["type"] == "node" and member.get("role", "").startswith("stop"):
                node = nodes.get(member["ref"])
                if node and node["id"] not in seen and node.get("tags", {}).get("name"):
                    seen.add(node["id"])
                    stops.append((node["tags"]["name"], node["lat"], node["lon"]))
        if len(stops) < 2:
            for member in rel.get("members", []):
                if member["type"] == "node" and member.get("role", "").startswith("platform"):
                    node = nodes.get(member["ref"])
                    if node and node["id"] not in seen and node.get("tags", {}).get("name"):
                        seen.add(node["id"])
                        stops.append((node["tags"]["name"], node["lat"], node["lon"]))
        ways = [[(p["lat"], p["lon"]) for p in m["geometry"]] for m in rel.get("members", [])
                if m["type"] == "way" and m.get("geometry") and m.get("role", "") in ("", "forward", "backward")]
        if len(stops) < 2 or not ways:
            continue
        key = (network, ref)
        score = len(stops)
        if key not in candidates or score > candidates[key][0]:
            candidates[key] = (score, tags, stops, ways)
    stations = []
    lines = []

    def station_index(name, lat, lon):
        for i, s in enumerate(stations):
            if s["name"] == name and distance((s["lat"], s["lon"]), (lat, lon), cos_lat) < 800:
                return i
        stations.append({"name": name, "lat": round(lat, 6), "lon": round(lon, 6)})
        return len(stations) - 1

    for (network, ref), (score, tags, stops, ways) in sorted(candidates.items(), key=lambda kv: kv[0][1]):
        chain = stitch(ways, cos_lat)
        if len(chain) < 2:
            continue
        shape = simplify([(round(a, 6), round(b, 6)) for a, b in chain], 3, cos_lat)
        cumulative = [0.0]
        for a, b in zip(shape, shape[1:]):
            cumulative.append(cumulative[-1] + distance(a, b, cos_lat))
        placed = []
        for name, lat, lon in stops:
            d, along = project((lat, lon), shape, cumulative, cos_lat)
            if d <= 400:
                placed.append((along, d, name, lat, lon))
        placed.sort()
        unique = []
        for item in placed:
            if unique and unique[-1][2] == item[2] and item[0] - unique[-1][0] < 300:
                continue
            unique.append(item)
        if len(unique) < 2:
            continue
        line_stops = []
        for along, d, name, lat, lon in unique:
            line_stops.append({"station": station_index(name, lat, lon), "along": round(along, 1), "offset": round(d, 1)})
        name = re.sub(r"\s*[\(（].*[\)）]\s*$", "", tags.get("name", ""))
        if "：" in name:
            name = name.split("：")[0]
        if ":" in name:
            name = name.split(":")[0]
        lines.append({"ref": ref, "name": name.strip() or ref, "stops": line_stops,
                      "shape": [[a, b] for a, b in shape],
                      "shapeAlong": [round(c, 1) for c in cumulative],
                      "length": round(cumulative[-1], 1)})
    if not lines:
        return None
    used = sorted({s["station"] for l in lines for s in l["stops"]})
    remap = {old: new for new, old in enumerate(used)}
    stations = [stations[i] for i in used]
    for l in lines:
        for s in l["stops"]:
            s["station"] = remap[s["station"]]
    return {"source": SOURCE, "city": name_cn, "stations": stations, "lines": lines}


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(",", ":"))


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def describe(city_id, name, name_en, bbox):
    base = os.path.join(ROOT, "cities", city_id)
    files = {}
    for kind in ("metro", "tunnels", "signals"):
        if os.path.exists(os.path.join(base, kind + ".json")):
            files[kind] = "cities/%s/%s.json" % (city_id, kind)
    return {"id": city_id, "name": name, "nameEn": name_en, "bbox": list(bbox), "files": files,
            "sha256": {k: digest(os.path.join(ROOT, v)) for k, v in files.items()},
            "bytes": {k: os.path.getsize(os.path.join(ROOT, v)) for k, v in files.items()}}


def build_city(city_id, name, name_en, bbox):
    if os.environ.get("REUSE") == "1" and os.path.exists(os.path.join(ROOT, "cities", city_id, "tunnels.json")):
        return describe(city_id, name, name_en, bbox)
    box = bbox_text(bbox)
    cos_lat = math.cos(math.radians((bbox[0] + bbox[2]) / 2))
    base = os.path.join(ROOT, "cities", city_id)
    tunnels = query('[out:json][timeout:120];way["tunnel"~"^(yes|covered|passage)$"]["highway"]%s;out geom;' % box)
    if tunnels is None:
        return None
    time.sleep(10)
    signals = query('[out:json][timeout:120];node["highway"="traffic_signals"]%s;out;' % box)
    if signals is None:
        return None
    time.sleep(10)
    metro_raw = query('[out:json][timeout:120];relation["route"~"^(subway|light_rail)$"]%s->.r;.r out geom;node(r.r);out;' % box)
    if metro_raw is None:
        return None
    files = {}
    write_json(os.path.join(base, "tunnels.json"),
               {"source": SOURCE, "region": city_id, "tunnels": build_tunnels(tunnels, cos_lat)})
    files["tunnels"] = "cities/%s/tunnels.json" % city_id
    write_json(os.path.join(base, "signals.json"),
               {"source": SOURCE, "region": city_id, "signals": build_signals(signals)})
    files["signals"] = "cities/%s/signals.json" % city_id
    metro = build_metro(metro_raw, cos_lat, name)
    metro_path = os.path.join(base, "metro.json")
    if metro:
        write_json(metro_path, metro)
        files["metro"] = "cities/%s/metro.json" % city_id
    elif os.path.exists(metro_path):
        os.remove(metro_path)
    return {"id": city_id, "name": name, "nameEn": name_en, "bbox": list(bbox), "files": files,
            "sha256": {k: digest(os.path.join(ROOT, v)) for k, v in files.items()},
            "bytes": {k: os.path.getsize(os.path.join(ROOT, v)) for k, v in files.items()}}


def main():
    wanted = set(sys.argv[1:])
    index_path = os.path.join(ROOT, "index.json")
    entries = {}
    if os.path.exists(index_path):
        with open(index_path, encoding="utf-8") as handle:
            entries = {c["id"]: c for c in json.load(handle)["cities"]}
    skipped = []
    for city_id, name, name_en, bbox in CITIES:
        if wanted and city_id not in wanted:
            continue
        print("building", city_id, flush=True)
        entry = build_city(city_id, name, name_en, bbox)
        if entry is None:
            skipped.append(city_id)
        else:
            entries[city_id] = entry
            print("  ok", entry["bytes"], flush=True)
        time.sleep(12)
        order = [c[0] for c in CITIES]
        write_json(index_path, {"version": 1, "updated": date.today().isoformat(),
                                "cities": sorted(entries.values(), key=lambda c: order.index(c["id"]))})
    print("skipped", skipped)


if __name__ == "__main__":
    main()
