"""Tests for btcontroller constants and helpers."""

from custom_components.btcontroller.const import vendor_from_address


def test_vendor_from_address_known_prefix() -> None:
    """Known OUI should return a vendor name."""
    assert vendor_from_address("54:c9:df:aa:bb:cc") == "Sony"


def test_vendor_from_address_unknown_prefix() -> None:
    """Unknown OUI should return None."""
    assert vendor_from_address("12:34:56:78:90:AB") is None
