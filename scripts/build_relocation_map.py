#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지방이전 탭 지도용 데이터를 만든다.

1) data/relocation_map.json — 시·도 17개 경계 SVG(어제 픽토그램 지도와 같은
   투영·좌표계). 원본은 /workspace/scratch/heatmap/map_paths.json
   (Natural Earth 1:10m Admin 1 — Public Domain, 등장방형 투영·위도 36° 보정).
2) data/relocation_sigungu.json — 지방이전 권역 8개 시·도의 시·군·구 경계 SVG.
   원본은 통계청(KOSTAT) 2013 센서스용 행정구역경계 GeoJSON
   (southkorea/southkorea-maps 경유 · 라이선스: KOSTAT "Free to share or remix").
   시·도 경계와 같은 투영으로 옮기고, 0.6km 단위로 단순화해 용량을 줄인다.

사용:
    python3 scripts/build_relocation_map.py \
        --provinces /workspace/scratch/heatmap/map_paths.json \
        --sigungu   /workspace/nonghyup-jobs/data/skorea_municipalities.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

# 어제 픽토그램 지도(gen_korea_map.py)와 같은 투영 파라미터
LAT0 = 36.0
COS = math.cos(math.radians(LAT0))
LON_MIN, LON_MAX = 125.95, 129.65
LAT_MIN, LAT_MAX = 33.10, 38.70
W = 560.0
SCALE = W / ((LON_MAX - LON_MIN) * COS)
H = (LAT_MAX - LAT_MIN) * SCALE
TOL = 0.006  # degrees (~0.6 km) — 시·도 경계와 같은 단순화 수준

# 시·도 코드 앞 두 자리(KOSTAT) → 지도 province id
SIDO_CODE = {
    "11": "seoul", "21": "busan", "22": "daegu", "23": "incheon", "24": "gwangju",
    "25": "daejeon", "26": "ulsan", "29": "sejong", "31": "gyeonggi", "32": "gangwon",
    "33": "chungbuk", "34": "chungnam", "35": "jeonbuk", "36": "jeonnam",
    "37": "gyeongbuk", "38": "gyeongnam", "39": "jeju",
}
# 지방이전 7개 권역에 들어가는 시·도만 저장한다(나머지 9개 시도는 그대로 둔다)
TARGET = ["sejong", "jeonbuk", "busan", "daegu", "jeonnam", "gwangju", "gyeongbuk", "daejeon"]
NAME_FIX = {"세종시": "세종특별자치시", "전주시덕진구": "전주시 덕진구", "전주시완산구": "전주시 완산구",
            "포항시북구": "포항시 북구", "포항시남구": "포항시 남구"}
# 지도 라벨용 짧은 이름(작은 구 안에서 글자가 겹치지 않게)
NAME_LABEL = {"전주시 완산구": "완산구", "전주시 덕진구": "덕진구",
              "포항시 남구": "포항 남구", "포항시 북구": "포항 북구"}
# 작은 시·군·구 라벨이 서로 겹치지 않게 살짝 옮기는 오프셋(지도 좌표, label_dx·label_dy)
LABEL_OFFSET = {
    "전주시 완산구": (-2.6, 6.3),
    "전주시 덕진구": (0.0, -3.0),
    "완주군": (19.3, -7.6),
}


def proj(lon: float, lat: float) -> tuple[float, float]:
    return (round((lon - LON_MIN) * COS * SCALE, 1), round((LAT_MAX - lat) * SCALE, 1))


def ring_area(ring):
    s = 0.0
    for i in range(len(ring) - 1):
        s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return abs(s) / 2


def douglas_peucker(pts, tol):
    if len(pts) <= 2:
        return pts
    x1, y1 = pts[0]
    x2, y2 = pts[-1]
    dx, dy = x2 - x1, y2 - y1
    den = math.hypot(dx, dy)
    best, idx = -1.0, -1
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        dist = (abs(dy * px - dx * py + x2 * y1 - y2 * x1) / den) if den else math.hypot(px - x1, py - y1)
        if dist > best:
            best, idx = dist, i
    if best > tol:
        return douglas_peucker(pts[:idx + 1], tol)[:-1] + douglas_peucker(pts[idx:], tol)
    return [pts[0], pts[-1]]


def geom_to_path(geom) -> str:
    """GeoJSON Polygon/MultiPolygon → SVG path d (투영 후 단순화)."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    parts = []
    for poly in polys:
        for ring in poly[:1]:  # 외곽선만(구멍은 시군구 경계에서 거의 없음)
            pts = [(p[0], p[1]) for p in ring]
            if pts and pts[0] == pts[-1]:
                pts = pts[:-1]
            if len(pts) < 3:
                continue
            # 아주 작은 섬·섬조각은 생략(면적 0.0002 deg² ≈ 2.5km² 미만)
            if ring_area(pts + [pts[0]]) < 0.0002:
                continue
            simp = douglas_peucker(pts + [pts[0]], TOL)[:-1]
            if len(simp) < 3:
                continue
            coords = [proj(lon, lat) for lon, lat in simp]
            parts.append("M" + "L".join(f"{x:g},{y:g}" for x, y in coords) + "Z")
    return "".join(parts)


def path_bbox(d: str):
    xs, ys = [], []
    for seg in d.split("Z"):
        for pair in seg.lstrip("M").split("L"):
            if not pair:
                continue
            x, y = pair.split(",")
            xs.append(float(x))
            ys.append(float(y))
    if not xs:
        return None
    return [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provinces", default="/workspace/scratch/heatmap/map_paths.json")
    ap.add_argument("--sigungu", default="/workspace/nonghyup-jobs/data/skorea_municipalities.json")
    args = ap.parse_args()

    prov = json.load(open(args.provinces, encoding="utf-8"))
    out_prov = {"width": prov["width"], "height": prov["height"],
                "projection": {"lonMin": LON_MIN, "lonMax": LON_MAX, "latMin": LAT_MIN,
                               "latMax": LAT_MAX, "lat0": LAT0},
                "source": "Natural Earth 1:10m Admin 1 – States, Provinces (Public Domain)",
                "provinces": []}
    bboxes = {}
    for p in prov["provinces"]:
        d = p["d"]
        bboxes[p["id"]] = path_bbox(d)
        out_prov["provinces"].append({"id": p["id"], "name": p["name"], "d": d,
                                      "bbox": bboxes[p["id"]]})
    with open(os.path.join(DATA, "relocation_map.json"), "w", encoding="utf-8") as f:
        json.dump(out_prov, f, ensure_ascii=False, separators=(",", ":"))
    print("relocation_map.json", os.path.getsize(os.path.join(DATA, "relocation_map.json")), "bytes")

    geo = json.load(open(args.sigungu, encoding="utf-8"))
    out = {"projection": out_prov["projection"], "width": round(W), "height": round(H),
           "source": "통계청(KOSTAT) 2013 센서스용 행정구역경계 · southkorea/southkorea-maps 경유",
           "license": "KOSTAT: Free to share or remix (출처 표시)",
           "note": "2013년 기준 경계입니다(2023년 대구 편입 군위군은 경북으로 표기, 전북은 2024년 특별자치도 승격 전 구역). 시·도 경계와 같은 등장방형 투영(위도 36° 보정)이며 약 0.6km 단위로 단순화했습니다. 작은 섬은 뺐습니다.",
           "provinces": {}}
    counts = {}
    for feature in geo["features"]:
        code = feature["properties"]["code"]
        pid = SIDO_CODE.get(code[:2])
        if pid not in TARGET:
            continue
        d = geom_to_path(feature["geometry"])
        if not d:
            continue
        name = NAME_FIX.get(feature["properties"]["name"], feature["properties"]["name"])
        item = {"code": code, "name": name, "label": NAME_LABEL.get(name, name), "d": d}
        # 라벨 위치(외곽선 점들의 평균) — 시·군·구 확대 시 이름 표시용
        xs = [float(p.split(",")[0]) for p in re.findall(r"[-0-9.]+,[-0-9.]+", d)]
        ys = [float(p.split(",")[1]) for p in re.findall(r"[-0-9.]+,[-0-9.]+", d)]
        item["cx"], item["cy"] = round(sum(xs) / len(xs), 1), round(sum(ys) / len(ys), 1)
        if name in LABEL_OFFSET:
            item["label_dx"], item["label_dy"] = LABEL_OFFSET[name]
        out["provinces"].setdefault(pid, []).append(item)
        counts[pid] = counts.get(pid, 0) + 1
    for pid in out["provinces"]:
        out["provinces"][pid].sort(key=lambda x: x["code"])
    path = os.path.join(DATA, "relocation_sigungu.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("relocation_sigungu.json", os.path.getsize(path), "bytes", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
