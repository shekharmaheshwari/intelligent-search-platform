# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

"""
Copy pages from the standalone isp-page-builder database into ISP's ``site_pages``.

    SOURCE_DATABASE_URL=postgresql://isp:isp@localhost:5433/isp_page_builder \\
    DATABASE_URL=postgresql://isp:isp-dev-password@localhost:5432/isp \\
    python sitebuilder/scripts/import_pages.py [--dry-run]

- Page ids are kept, so existing ``/p/<id>`` links keep working.
- Safe to re-run: pages already in ISP are skipped, never overwritten.
- Pages whose index no longer exists in ISP are skipped (reported).
- A slug already taken in ISP is dropped from the imported page (reported);
  the page stays reachable by id.

Needs only ``asyncpg`` (already an ISP backend dependency).
"""
from __future__ import annotations
import asyncio
import json
import os
import sys

import asyncpg


async def main(dry_run: bool) -> int:
    src_url, dst_url = os.environ.get("SOURCE_DATABASE_URL"), os.environ.get("DATABASE_URL")
    if not src_url or not dst_url:
        print("Set SOURCE_DATABASE_URL (standalone builder) and DATABASE_URL (ISP).", file=sys.stderr)
        return 2

    src = await asyncpg.connect(src_url)
    dst = await asyncpg.connect(dst_url)
    try:
        rows = await src.fetch("SELECT id, index_id, slug, config, created_at FROM isp_pages ORDER BY created_at")
        print(f"{len(rows)} page(s) in the standalone builder")
        imported = skipped = 0
        for r in rows:
            label = f"{r['id']} ({r['slug'] or 'no slug'})"
            if await dst.fetchval("SELECT 1 FROM site_pages WHERE id = $1", r["id"]):
                print(f"  skip  {label}: already in ISP"); skipped += 1; continue
            if not await dst.fetchval("SELECT 1 FROM indexes WHERE id = $1", r["index_id"]):
                print(f"  skip  {label}: index {r['index_id']} not in ISP"); skipped += 1; continue

            cfg = r["config"] if isinstance(r["config"], dict) else json.loads(r["config"])
            slug = r["slug"]
            if slug and await dst.fetchval("SELECT 1 FROM site_pages WHERE slug = $1", slug):
                print(f"  note  {label}: slug '{slug}' already used in ISP — imported without it")
                slug, cfg = None, {**cfg, "slug": ""}

            if not dry_run:
                await dst.execute(
                    """
                    INSERT INTO site_pages (id, index_id, slug, config, created_at, updated_at)
                    VALUES ($1, $2, $3, $4::jsonb, COALESCE($5, now()), COALESCE($5, now()))
                    """,
                    r["id"], r["index_id"], slug, json.dumps(cfg), r["created_at"],
                )
            print(f"  {'would import' if dry_run else 'import'} {label}")
            imported += 1
        print(f"done: {imported} {'to import' if dry_run else 'imported'}, {skipped} skipped")
        return 0
    finally:
        await src.close()
        await dst.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main("--dry-run" in sys.argv)))
