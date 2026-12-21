# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Checks across a site and its pages (docs/style.md §2.2, §6.1). Rules apply to
the composed page — the site's shared sections plus the page's own — so a page
can't add a second header when the site shares one (it can only hide it).
"""
from __future__ import annotations

from isp.models.page import PageConfig
from isp.models.site import SiteConfig
from isp.services.infra.site_layout import LayoutError, validate_layout

ISP_POWERED = {"product-rail"}


class SiteError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def _header_wants_search(section: dict) -> bool:
    return section.get("type") == "header" and section.get("visible", True) \
        and (section.get("style", {}).get("settings", {}).get("search", "box") != "none")


def _page_problems(site: SiteConfig, page_id: str, cfg: PageConfig, label: str) -> list[str]:
    problems: list[str] = []
    if cfg.layout is None:
        return [f"{label}: pages in a site need their own sections (customise the layout first)"]
    shared = [s.model_dump(exclude_none=True) for s in site.shared]
    own = cfg.layout.section_dicts()
    try:
        validate_layout(own, kind=cfg.kind, shared=shared, aside=cfg.layout.aside)
    except LayoutError as e:
        problems += [f"{label}: {p}" for p in e.problems]
    hidden = set(cfg.hidden_shared)
    shown = [s for s in shared if s["role"] not in hidden] + own
    if not site.search_page_id and any(_header_wants_search(s) for s in shown):
        problems.append(f"{label}: the header shows search but the site has no search page (set one, or set header search to none)")
    for s in own:
        if s["type"] in ISP_POWERED and not s.get("content", {}).get("source") and site.default_source is None:
            problems.append(f"{label}: section '{s['id']}' needs a source (or a default source on the site)")
    if site.search_page_id and site.search_page_id == page_id and cfg.kind != "search":
        problems.append(f"{label}: the site's search page must be a search page")
    return problems


def check_page_in_site(site: SiteConfig, page_id: str, cfg: PageConfig) -> None:
    """A page being saved into ``site``. Raises SiteError."""
    problems = _page_problems(site, page_id, cfg, f"page '{cfg.slug or page_id}'")
    if problems:
        raise SiteError(problems)


def check_site(site: SiteConfig, pages: dict[str, PageConfig]) -> None:
    """A site being saved, with every page in it (id → config). Raises SiteError naming the pages."""
    problems: list[str] = []
    if site.home_page_id and site.home_page_id not in pages:
        problems.append("the home page must be a page in this site")
    if site.search_page_id and site.search_page_id not in pages:
        problems.append("the search page must be a page in this site")
    if not site.search_page_id:
        shared_search = [s for s in site.shared if _header_wants_search(s.model_dump())]
        if shared_search and not pages:
            problems.append("the shared header shows search but the site has no search page")
    for pid, cfg in pages.items():
        problems += _page_problems(site, pid, cfg, f"page '{cfg.slug or pid}'")
    if problems:
        raise SiteError(problems)
