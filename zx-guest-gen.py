#!/usr/bin/env python3
"""ZX Guest Account Manager for SHAKIB PREMIUM.

Local-only helper: imports and validates guest credentials you already own,
then exports them in JSON/TXT formats. It does not register accounts with a
third-party service or request/store access tokens.
"""
import json, os, sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
JSON_FILE = BASE / "guest_accounts.json"
TXT_FILE = BASE / "guest_accounts.txt"


def load_records():
    if not JSON_FILE.exists():
        return []
    try:
        data = json.loads(JSON_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        print("Could not read guest_accounts.json; starting with an empty list.")
        return []


def normalize(uid, password, region="BD"):
    uid, password = str(uid or "").strip(), str(password or "").strip()
    if not uid or not password:
        return None
    return {"uid": uid, "password": password, "region": str(region or "BD").upper(),
            "source": "local-import", "updated_at": datetime.now().isoformat(timespec="seconds")}


def import_file(path):
    p = Path(path).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    if p.suffix.lower() == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict): data = data.get("accounts", [data])
        if not isinstance(data, list): raise ValueError("JSON must contain a list of account objects.")
        rows = []
        for item in data:
            if isinstance(item, dict):
                uid = item.get("uid") or item.get("guest_uid") or item.get("com.garena.msdk.guest_uid")
                pw = item.get("password") or item.get("guest_password") or item.get("com.garena.msdk.guest_password")
                row = normalize(uid, pw, item.get("region", "BD"))
                if row: rows.append(row)
        return rows
    rows = []
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"): continue
        if ":" in line:
            uid, pw = line.split(":", 1)
            row = normalize(uid, pw)
            if row: rows.append(row)
    return rows


def save(records):
    dedup = {}
    for row in records:
        if isinstance(row, dict):
            item = normalize(row.get("uid"), row.get("password"), row.get("region", "BD"))
            if item: dedup[item["uid"]] = {**row, **item}
    rows = list(dedup.values())
    JSON_FILE.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    TXT_FILE.write_text("".join(f'{r["uid"]}:{r["password"]}\n' for r in rows), encoding="utf-8")
    return rows


def main():
    print("\n  SHAKIB PREMIUM · ZX GUEST ACCOUNT MANAGER")
    print("  Local import/export only — no remote account creation or token requests.\n")
    records = load_records()
    while True:
        print(f"\n  Stored records: {len(records)}")
        print("  [1] Import existing accounts from .txt/.json")
        print("  [2] Validate and re-export stored records")
        print("  [3] Exit")
        choice = input("  Select: ").strip()
        if choice == "1":
            path = input("  File path: ").strip().strip('"')
            try:
                imported = import_file(path)
                records = save(records + imported)
                print(f"  Imported {len(imported)} valid record(s); {len(records)} unique UID(s) saved.")
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                print(f"  Import failed: {exc}")
        elif choice == "2":
            records = save(records)
            print(f"  Saved {len(records)} unique record(s) to guest_accounts.json and guest_accounts.txt")
        elif choice == "3":
            break
        else:
            print("  Choose 1, 2, or 3.")

if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: print("\nStopped.")
