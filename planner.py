"""Planificador del currículo: genera schedule.csv, baseline.csv y schedule.ics."""
import csv
import datetime as dt
import sys
from collections import defaultdict
from pathlib import Path
import yaml

ROOT = Path(__file__).parent
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
TIER = {"core": 0, "extended": 1, "optional": 2}
FIELDS = ["date", "topic", "name", "track", "minutes"]

def fmt(d):
    return f"{d.day:02d} {MONTHS[d.month - 1]}"

def as_date(x):
    return x if isinstance(x, dt.date) else dt.date.fromisoformat(str(x))

def load():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    cur = yaml.safe_load((ROOT / "curriculum.yaml").read_text(encoding="utf-8"))
    ids = {t["id"] for t in cur}
    for t in cur:
        bad = [p for p in t.get("prereqs", []) if p not in ids]
        if bad:
            raise ValueError(f"{t['id']}: prerrequisito desconocido {bad}")
    return cfg, cur

def read_log():
    f = ROOT / "progress.csv"
    if not f.exists():
        return []
    with f.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))

def build(cfg, cur, log, today=None):
    today = today or dt.date.today()
    topics = [t for t in cur if cfg.get("include_optional") or t["tier"] != "optional"]
    by_id = {t["id"]: t for t in topics}
    order = {t["id"]: i for i, t in enumerate(cur)}
    logged = defaultdict(float)
    for r in log:
        if (r.get("tipo") or "estudio") == "estudio":
            logged[r["topic"]] += float(r["hours"])
    rem = {t["id"]: max(0, round(t["hours"] * 60 - logged[t["id"]] * 60)) for t in topics}
    tracks = sorted({t["track"] for t in topics})
    spent = defaultdict(float)
    for tid, h in logged.items():
        if tid in by_id:
            spent[by_id[tid]["track"]] += h * 60
    phases = sorted(cfg["phases"], key=lambda p: as_date(p["from"]))
    block = cfg.get("block", 90)
    def ready(t):
        return rem[t["id"]] > 0 and all(rem.get(p, 0) <= 0 for p in t.get("prereqs", []))
    sessions, day, end = [], max(as_date(cfg["start"]), today), as_date(cfg["end"])
    while day <= end:
        active = [p for p in phases if as_date(p["from"]) <= day]
        hours = active[-1]["weekly"].get(DAYS[day.weekday()]) if active else None
        if hours:
            share = active[-1]["share"]
            minutes = int(hours * 60 * (1 - cfg.get("buffer", 0)))
            n = max(1, round(minutes / block))
            for i in range(n):
                left = minutes // n + (1 if i < minutes % n else 0)
                tr = None
                while left > 0:
                    cands = {}
                    for k in tracks:
                        rt = sorted((t for t in topics if t["track"] == k and ready(t)),
                                    key=lambda t: (TIER[t["tier"]], order[t["id"]]))
                        if rt:
                            cands[k] = rt[0]
                    if not cands:
                        break
                    if tr not in cands:
                        tr = min(cands, key=lambda k: spent[k] / max(share.get(k, 0.01), 0.01))
                    t = cands[tr]
                    step = min(left, rem[t["id"]])
                    rem[t["id"]] -= step
                    spent[tr] += step
                    left -= step
                    last = sessions[-1] if sessions else None
                    if last and last["topic"] == t["id"] and last["date"] == day:
                        last["minutes"] += step
                    else:
                        sessions.append({"date": day, "topic": t["id"], "minutes": step})
        day += dt.timedelta(days=1)
    return sessions, [(k, v) for k, v in rem.items() if v > 0]

def write_csv(sessions, by_id, path):
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for s in sessions:
            t = by_id[s["topic"]]
            w.writerow({"date": s["date"], "topic": t["id"], "name": t["name"],
                         "track": t["track"], "minutes": s["minutes"]})

def write_ics(sessions, by_id, path):
    esc = lambda x: x.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//plan-cuantitativo//ES"]
    for s in sessions:
        d, t = s["date"], by_id[s["topic"]]
        out += ["BEGIN:VEVENT", f"UID:{d}-{t['id']}@plan-cuantitativo", f"DTSTAMP:{stamp}",
                f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + dt.timedelta(days=1):%Y%m%d}",
                esc(f"SUMMARY:{t['id']} {t['name']} ({s['minutes']} min)"),
                esc(f"DESCRIPTION:{t['resource']}"), "END:VEVENT"]
    out.append("END:VCALENDAR")
    (ROOT / "schedule.ics").write_text("\r\n".join(out), encoding="utf-8")

def run(today=None, reset=False):
    cfg, cur = load()
    by_id = {t["id"]: t for t in cur}
    sessions, left = build(cfg, cur, read_log(), today)
    write_csv(sessions, by_id, ROOT / "schedule.csv")
    write_ics(sessions, by_id, ROOT / "schedule.ics")
    base = ROOT / "baseline.csv"
    if reset or not base.exists():
        write_csv(build(cfg, cur, [], as_date(cfg["start"]))[0], by_id, base)
    return sessions, left

if __name__ == "__main__":
    cfg, cur = load()
    sessions, left = run(reset="--reset-baseline" in sys.argv)
    print(f"{len(sessions)} sesiones planificadas hasta {fmt(as_date(cfg['end']))}")
    for tid, minutes in left:
        print(f"NO CABE: {tid} ({minutes/60:.1f} h pendientes)")
