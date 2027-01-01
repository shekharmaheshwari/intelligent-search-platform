# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
A store's payment system: provider, test or live mode, keys (write-only,
stored encrypted) and the rules checkout follows. Tax and shipping must be
chosen explicitly; there is no silent default.
"""
from __future__ import annotations

from typing import Literal

from checkout_adapters import ProviderConfig
from pydantic import BaseModel, Field, field_validator, model_validator

from isp.models.money import is_known

Provider = Literal["stripe"]
Mode = Literal["test", "live"]
COUNTRY = r"^[A-Z]{2}$"


class PaymentSettings(BaseModel):
    # provider: the payment page adds tax (prices exclude it); included: prices
    # already include tax; none: no tax. Chosen on purpose, never defaulted.
    tax_mode:        Literal["provider", "included", "none"]
    # provider: the payment system's own shipping rates; fixed: one rate; none.
    shipping_mode:   Literal["provider", "fixed", "none"]
    fixed_shipping:  int = Field(0, ge=0, le=10_000_000)
    # Stripe shipping rate ids (shr_…) when shipping_mode is provider.
    shipping_rate_ids: list[str] = Field(default_factory=list, max_length=5)
    # Countries the payment page asks a shipping address for (ISO 3166 alpha-2).
    shipping_countries: list[str] = Field(default_factory=list, max_length=60)
    # block: refuse checkout when live stock can't be confirmed; allow: go on with the index's stock.
    stock_policy:    Literal["block", "allow"] = "block"
    # Used when the store's products carry no currency.
    default_currency: str = Field("", max_length=3)

    @field_validator("default_currency")
    @classmethod
    def _currency(cls, v: str) -> str:
        v = v.upper()
        if v and not is_known(v):
            raise ValueError(f"Unknown currency '{v}'")
        return v

    @field_validator("shipping_countries")
    @classmethod
    def _countries(cls, v: list[str]) -> list[str]:
        import re
        out = [c.upper() for c in v]
        if any(not re.match(COUNTRY, c) for c in out):
            raise ValueError("Shipping countries are two-letter codes, e.g. US")
        return out

    @field_validator("shipping_rate_ids")
    @classmethod
    def _rates(cls, v: list[str]) -> list[str]:
        if any(not r.startswith("shr_") or len(r) > 64 for r in v):
            raise ValueError("Shipping rate ids start with shr_")
        return v

    def to_provider_config(self) -> ProviderConfig:
        """The provider-facing part of these settings (tax and shipping). Stock policy and
        default currency are ISP checkout rules and stay here."""
        return ProviderConfig(tax_mode=self.tax_mode, shipping_mode=self.shipping_mode,
                              fixed_shipping=self.fixed_shipping,
                              shipping_rate_ids=tuple(self.shipping_rate_ids),
                              shipping_countries=tuple(self.shipping_countries))

    @model_validator(mode="after")
    def _consistent(self) -> PaymentSettings:
        if self.shipping_mode == "provider" and not self.shipping_rate_ids:
            raise ValueError("Provider shipping needs at least one shipping rate id")
        if self.shipping_mode != "none" and not self.shipping_countries:
            raise ValueError("Shipping needs the countries you ship to")
        return self


class PaymentSecretsIn(BaseModel):
    """Write-only: None keeps the saved value."""
    secret_key:     str | None = Field(None, max_length=255)
    webhook_secret: str | None = Field(None, max_length=255)


class PaymentConnectionIn(BaseModel):
    store_id: str = Field(min_length=1, max_length=64)
    provider: Provider = "stripe"
    name:     str = Field(min_length=1, max_length=80)
    mode:     Mode = "test"
    settings: PaymentSettings
    secrets:  PaymentSecretsIn = Field(default_factory=PaymentSecretsIn)
    active:   bool = True


class PaymentConnectionPatch(BaseModel):
    name:     str | None = Field(None, min_length=1, max_length=80)
    mode:     Mode | None = None
    settings: PaymentSettings | None = None
    secrets:  PaymentSecretsIn | None = None
    active:   bool | None = None


class PaymentConnection(BaseModel):
    id:        str
    store_id:  str
    provider:  Provider
    name:      str
    mode:      Mode
    settings:  PaymentSettings
    active:    bool
    # Which secrets are saved; the values are never returned.
    secret_key_saved:     bool = False
    webhook_secret_saved: bool = False
    # Where to point the provider's webhook (path; prefix with the API's public URL).
    webhook_path: str = ""
