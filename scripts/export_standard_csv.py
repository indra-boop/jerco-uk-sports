"""Export the scraper's native snapshot to JERCO schedule CSV v1."""
import argparse
import csv
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

SOURCE = "wheresthematch"
COLUMNS = (
    "schema_version source source_event_id title sport competition home away venue "
    "start_utc end_utc date_wita time_wita end_date_wita end_time_wita channels "
    "is_live live_status_raw event_url source_status verification_status verified_at_utc"
).split()
WITA = timezone(timedelta(hours=8))


def instant(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError(f"timestamp requires UTC offset: {value!r}")
    return parsed.astimezone(timezone.utc)


def iso(value):
    return value.isoformat().replace("+00:00", "Z") if value else ""


def records(source_file):
    with source_file.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        required = {"title", "tanggal", "time WITA", "channel_1"}
        missing = required.difference(reader.fieldnames or ())
        if missing:
            raise ValueError(f"missing native columns: {sorted(missing)}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"invalid field count at CSV line {reader.line_num}")
            yield row


def local_instant(date, clock):
    if not date or not clock:
        return ""
    for date_format in ("%d/%m/%y", "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            day = datetime.strptime(date, date_format).date()
            break
        except ValueError:
            continue
    else:
        raise ValueError(f"invalid WITA date: {date!r}")
    # The legacy WTM writer represented the first hour of the date as 24:xx.
    clock = clock.strip().upper().replace(" ", "")
    if clock.startswith("24:"):
        clock = "00:" + clock[3:]
    fmt = "%I:%M%p" if clock.endswith(("AM", "PM")) else "%H:%M"
    time = datetime.strptime(clock, fmt).time()
    return datetime.combine(day, time, WITA).isoformat()


def normalize(r):
    channels = [r[key] for key in sorted((k for k in r if k.startswith("channel_") and k[8:].isdigit()),
                                         key=lambda k: int(k[8:])) if r[key]]
    return dict(title=r["title"], sport=r.get("sport"), competition=r.get("competition"),
                home=r.get("home"), away=r.get("away"), event_url=r.get("event_url"),
                channels=" | ".join(channels), start_utc=local_instant(r["tanggal"], r["time WITA"]))


def export(source_file, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with NamedTemporaryFile("w", encoding="utf-8", newline="", delete=False,
                                dir=destination.parent) as output:
            temp = Path(output.name)
            writer = csv.DictWriter(output, fieldnames=COLUMNS)
            writer.writeheader()
            count = 0
            for count, native in enumerate(records(source_file), 1):
                try:
                    row = normalize(native)
                    start = instant(row["start_utc"])
                    end = instant(row.get("end_utc"))
                    if not str(row.get("title") or "").strip() or start is None:
                        raise ValueError("missing title or start")
                    if end and end <= start:
                        raise ValueError("end must follow start")
                    local = start.astimezone(WITA)
                    local_end = end.astimezone(WITA) if end else None
                    status = str(row.pop("live_status", "") or "").strip()
                    flag = {"true": "true", "live": "true", "false": "false"}.get(status.lower(), "")
                    row.update(is_live=flag, live_status_raw=status)
                    row.update(schema_version="1", source=SOURCE, start_utc=iso(start),
                               end_utc=iso(end), date_wita=local.date().isoformat(),
                               time_wita=local.strftime("%H:%M"),
                               end_date_wita=local_end.date().isoformat() if local_end else "",
                               end_time_wita=local_end.strftime("%H:%M") if local_end else "",
                               verified_at_utc=iso(instant(row.get("verified_at_utc"))))
                    writer.writerow(row)
                except (ValueError, TypeError, KeyError) as error:
                    raise ValueError(f"{source_file}, record {count}: {error}") from error
            if count == 0:
                raise ValueError("empty input snapshot")
        os.replace(temp, destination)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, default=Path("standard/results.csv"))
    args = parser.parse_args()
    print(f"{SOURCE}: {export(args.input, args.output)} records -> {args.output}")
