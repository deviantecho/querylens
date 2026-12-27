import argparse

import pytest

from querylens.__main__ import port_number, positive_int


def test_port_number_accepts_os_assigned_and_regular_ports():
    assert port_number("0") == 0
    assert port_number("8766") == 8766
    assert port_number("65535") == 65535


@pytest.mark.parametrize("value", ["-1", "65536", "http"])
def test_port_number_rejects_out_of_range_and_non_numeric(value):
    with pytest.raises(argparse.ArgumentTypeError):
        port_number(value)


def test_positive_int_accepts_positive_counts():
    assert positive_int("1") == 1
    assert positive_int("210") == 210


@pytest.mark.parametrize("value", ["0", "-5", "1.5", "all"])
def test_positive_int_rejects_zero_negative_and_non_numeric(value):
    # 0 used to fall through to "run every case" in the AI evaluation,
    # so it must fail loudly instead of silently widening the run.
    with pytest.raises(argparse.ArgumentTypeError):
        positive_int(value)
