# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""Theme library table (``/v1/site-themes``)."""

SITE_THEMES_DDL = """
    CREATE TABLE IF NOT EXISTS site_themes (
        id          TEXT         PRIMARY KEY DEFAULT gen_random_uuid()::text,
        name        TEXT         NOT NULL,
        package     JSONB        NOT NULL,
        created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
        updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
    );
"""
