# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

"""Domain errors. Routers map them to HTTP status codes."""
from __future__ import annotations


class PipelineError(Exception):
    """Base class for pipeline domain errors."""


class PipelineNotFound(PipelineError):
    pass


class UnknownTab(PipelineError):
    pass


class PageTooDeep(PipelineError):
    pass


class SlugTaken(PipelineError):
    pass


class InvalidPipeline(PipelineError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors
