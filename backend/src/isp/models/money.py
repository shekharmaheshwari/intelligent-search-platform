# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0
"""
Money in a currency's minor unit (ISO 4217): cents for USD, whole yen for
JPY, fils (1/1000) for KWD. Amounts are integers; nothing here uses floats.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

# Currencies whose minor unit isn't 1/100 (ISO 4217).
_ZERO = frozenset("BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF".split())
_THREE = frozenset("BHD IQD JOD KWD LYD OMR TND".split())
# Active ISO 4217 codes; a cart can only check out in one of these.
KNOWN = frozenset("""
AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD
CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD
GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT
LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR
NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP
STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS VES VND VUV WST XAF XCD XOF
XPF YER ZAR ZMW ZWL
""".split())

_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def exponent(currency: str) -> int:
    """Digits after the decimal point: 0 (JPY), 2 (USD; also unknown/empty) or 3 (KWD)."""
    c = (currency or "").upper()
    return 0 if c in _ZERO else 3 if c in _THREE else 2


def is_known(currency: str) -> bool:
    return (currency or "").upper() in KNOWN


def parse_amount(value: Any) -> Decimal | None:
    """``12.5`` / ``"12.50"`` / ``"$1,299.00"`` → Decimal; None when there is no usable amount."""
    if isinstance(value, list):
        value = value[0] if value else None
    if isinstance(value, bool) or value is None:
        return None
    text = repr(value) if isinstance(value, (int, float)) else None
    if text is None:
        m = _NUMBER.search(str(value).replace(",", ""))
        if not m:
            return None
        text = m.group(0)
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return None if amount < 0 or not amount.is_finite() else amount


def to_minor(value: Any, currency: str) -> int | None:
    """A price in ``currency``'s minor unit, rounded half up; None when there is no usable price."""
    amount = parse_amount(value)
    if amount is None:
        return None
    return int((amount * (10 ** exponent(currency))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def rescale(amount: int, from_exp: int, to_exp: int) -> int:
    """An integer amount moved from one exponent to another (e.g. cents → whole yen)."""
    if from_exp == to_exp:
        return amount
    if to_exp > from_exp:
        return amount * 10 ** (to_exp - from_exp)
    return int((Decimal(amount) / (10 ** (from_exp - to_exp))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
