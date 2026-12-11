# SPDX-License-Identifier: AGPL-3.0-or-later
"""Export promoted community answers as a public ODbL dataset (JSON Lines). Run on the server, not from Discord.

  Docker:  docker compose exec eqoa-hive python export.py
           docker compose cp eqoa-hive:/data/backups/<file printed below> .
  Local:   python export.py [output.jsonl]

Leaves out Discord IDs, display names and votes. Answer text is published exactly as people typed it.
"""
import os, sys
from datetime import datetime, timezone

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import db  # noqa: E402


def main():
    if not os.path.exists(db.DB_PATH):
        raise SystemExit(f"No database at {db.DB_PATH}. Set EQOA_DB or run this where the bot runs.")
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        out_dir = os.environ.get("BACKUP_DIR", os.path.join(os.path.dirname(os.path.abspath(db.DB_PATH)), "backups"))
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"eqoa-hive-community-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.jsonl")
    data = db.export_community_jsonl()
    with open(path, "w", encoding="utf-8") as f:
        f.write(data + ("\n" if data else ""))
    n = len(data.splitlines()) if data else 0
    print(f"Exported {n} community answers (ODbL 1.0) to {path}")


if __name__ == "__main__":
    main()
