# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Saved page templates: a page kind and its sections, used to start pages. Every
save goes through :func:`validate_template`.
"""
from isp.services.infra.site_templates.package import (
    FORMAT, TemplateError, TemplatePackage, validate_template,
)
from isp.services.infra.site_templates.schema import SITE_TEMPLATES_DDL

__all__ = ["FORMAT", "SITE_TEMPLATES_DDL", "TemplateError", "TemplatePackage", "validate_template"]
