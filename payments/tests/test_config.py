# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""ProviderConfig is deeply immutable, so a config frozen for an order can't drift between retries."""
from __future__ import annotations

import dataclasses

import pytest

from checkout_adapters import ProviderConfig


def test_sequences_are_stored_as_tuples():
    c = ProviderConfig(tax_mode="none", shipping_mode="provider",
                       shipping_rate_ids=["shr_a", "shr_b"], shipping_countries=["US"])
    assert c.shipping_rate_ids == ("shr_a", "shr_b") and c.shipping_countries == ("US",)


def test_a_list_passed_in_can_be_changed_without_changing_the_config():
    countries = ["US", "CA"]
    c = ProviderConfig(tax_mode="none", shipping_mode="fixed", fixed_shipping=100, shipping_countries=countries)
    countries.append("MX")
    assert c.shipping_countries == ("US", "CA")


def test_fields_cannot_be_reassigned_or_mutated():
    c = ProviderConfig(tax_mode="none", shipping_mode="fixed", fixed_shipping=100, shipping_countries=("US",))
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.fixed_shipping = 0  # type: ignore[misc]
    with pytest.raises(AttributeError):
        c.shipping_countries.append("CA")  # type: ignore[attr-defined]


def test_configs_are_hashable_and_compare_by_value():
    a = ProviderConfig(tax_mode="provider", shipping_mode="none")
    assert a == ProviderConfig(tax_mode="provider", shipping_mode="none") and hash(a) == hash(dataclasses.replace(a))


@pytest.mark.parametrize("kwargs", [
    dict(tax_mode="vat", shipping_mode="none"),
    dict(tax_mode="none", shipping_mode="pickup"),
    dict(tax_mode="none", shipping_mode="fixed", fixed_shipping=-1),
    dict(tax_mode="none", shipping_mode="fixed", fixed_shipping=True),
    dict(tax_mode="none", shipping_mode="fixed", shipping_countries="US"),
    dict(tax_mode="none", shipping_mode="provider", shipping_rate_ids=[1]),
])
def test_invalid_values_are_refused(kwargs):
    with pytest.raises(ValueError):
        ProviderConfig(**kwargs)
