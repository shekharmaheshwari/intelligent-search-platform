# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Pipeline validation rules."""
from dataclasses import replace

import pytest

from isp.services.domain.pipeline.models import (
    Pipeline,
    PipelineSettings,
    PipelineSource,
)
from isp.services.domain.pipeline.validation import MAX_SOURCES, validate


def _ok() -> Pipeline:
    return Pipeline(id="p1", slug="mobile-store", name="Mobile Store", sources=(
        PipelineSource("phones", "Phones", 0), PipelineSource("acc", "Accessories", 1)))


def test_valid_pipeline_has_no_errors():
    assert validate(_ok()) == []
    assert validate(replace(_ok(), name="x" * 80)) == []


@pytest.mark.parametrize("change,message", [
    (lambda p: replace(p, name="  "), "Name is required"),
    (lambda p: replace(p, name="x" * 81), "Name can be at most 80"),
    (lambda p: replace(p, slug="Mobile Store"), "Slug must be"),
    (lambda p: replace(p, sources=p.sources + (PipelineSource("phones", "Again"),)), "only once"),
    (lambda p: replace(p, sources=(PipelineSource("a", ""),)), "needs a tab label"),
    (lambda p: replace(p, sources=(PipelineSource("a", "X"), PipelineSource("b", "x"))), "unique"),
    (lambda p: replace(p, sources=(PipelineSource("a", "x" * 41),)), "at most 40"),
    (lambda p: replace(p, sources=(PipelineSource("a", "A", card_mapping={"colour": "c"}),)), "unknown card fields colour"),
    (lambda p: replace(p, sources=(PipelineSource("a", "A", fixed_filter={"b": "x"}),)), "must be lists"),
    (lambda p: replace(p, sources=tuple(PipelineSource(str(i), str(i)) for i in range(MAX_SOURCES + 1))), "at most 20 sources"),
    (lambda p: replace(p, settings=PipelineSettings(show_all_tab=False)), "All tab is hidden"),
    (lambda p: replace(p, settings=PipelineSettings(default_tab="nope")), "default tab"),
    (lambda p: replace(p, settings=PipelineSettings(merge_strategy="magic")), "Unknown merge strategy"),
    (lambda p: replace(p, settings=PipelineSettings(source_timeout_s=30)), "timeout"),
    (lambda p: replace(p, settings=PipelineSettings(max_concurrency=0)), "concurrency"),
    (lambda p: replace(p, settings=PipelineSettings(max_all_page=0)), "page"),
])
def test_invalid_pipelines(change, message):
    errors = validate(change(_ok()))
    assert any(message in e for e in errors), errors


def test_default_tab_may_be_an_enabled_source_but_not_a_disabled_one():
    p = _ok()
    assert validate(replace(p, settings=PipelineSettings(default_tab="acc"))) == []
    disabled = replace(p, sources=(p.sources[0], replace(p.sources[1], enabled=False)),
                       settings=PipelineSettings(default_tab="acc"))
    assert any("default tab" in e for e in validate(disabled))
