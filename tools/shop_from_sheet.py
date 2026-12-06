#!/usr/bin/env python3
"""Turn rows from the "What we Need" tab of the Production Items List sheet into data/shop.json.

    python3 tools/shop_from_sheet.py rows.json

rows.json is the sheet's values as a list of rows (header first). An item goes on the
site only when "Show on Website" is checked and "Bought (hide from site)" is not. Nothing else
from the sheet is copied.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

OUT = Path(__file__).resolve().parent.parent / "data" / "shop.json"
LABELS = {"Production": "Studio equipment", "Design": "Set and design", "Back End": "Behind the scenes",
          "Prep": "Studio supplies", "Services": "Services", "Merch": "Merch"}


def truthy(v):
    return str(v).strip().upper() == "TRUE"


def clean_url(u):
    """Keep the product link, drop tracking junk (search/ad parameters, Amazon ref paths)."""
    u = (u or "").strip().split()[0] if (u or "").strip() else ""
    if not u.startswith("http"):
        return ""
    s = urlsplit(u)
    path = s.path
    if "amazon." in s.netloc:
        m = re.search(r"/dp/([A-Z0-9]{10})", path)
        if m:
            path = f"/dp/{m.group(1)}"
    return urlunsplit((s.scheme, s.netloc, path, "", ""))


def main(src):
    rows = json.loads(Path(src).read_text())
    head = [h.strip() for h in rows[0]]
    col = {h: i for i, h in enumerate(head) if h}

    def get(r, name):
        i = col.get(name)
        return r[i].strip() if i is not None and i < len(r) and isinstance(r[i], str) else (r[i] if i is not None and i < len(r) else "")

    items = []
    for r in rows[1:]:
        name = str(get(r, "Item Name")).strip()
        if not name or not truthy(get(r, "Show on Website")) or truthy(get(r, "Bought (hide from site)")):
            continue
        qty = str(get(r, "Quantity")).strip()
        alt = r[6] if len(r) > 6 else ""  # unlabeled column G holds an alternate product link
        items.append({
            "name": name,
            "group": LABELS.get(str(get(r, "Category")).strip(), "Other"),
            "qty": int(qty) if qty.isdigit() else None,
            "price": str(get(r, "Price")).strip(),
            "url": clean_url(get(r, "Link")),
            "alt_url": clean_url(alt),
        })
    OUT.write_text(json.dumps({"items": items}, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {len(items)} items to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
