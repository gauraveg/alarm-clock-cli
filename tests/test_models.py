import pytest

from alarm_clock.models import Alarm, format_12h, parse_time


@pytest.mark.parametrize(
    "value,expected",
    [
        ("07:30", "07:30"),
        ("19:05", "19:05"),
        ("0:00", "00:00"),
        ("23:59", "23:59"),
        ("7:30 AM", "07:30"),
        ("7:30am", "07:30"),
        ("7:30 PM", "19:30"),
        ("7:30pm", "19:30"),
        ("12:00 AM", "00:00"),
        ("12:00 PM", "12:00"),
        ("12:30 AM", "00:30"),
        ("  9:05  pm ", "21:05"),
    ],
)
def test_parse_time_valid(value, expected):
    assert parse_time(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "abc",
        "25:00",
        "07:60",
        "13:00 PM",  # 13 invalid on 12-hour clock
        "0:00 AM",   # 0 invalid on 12-hour clock
        "7",
        "7:5",
    ],
)
def test_parse_time_invalid(value):
    with pytest.raises(ValueError):
        parse_time(value)


@pytest.mark.parametrize(
    "hhmm,expected",
    [
        ("00:00", "12:00 AM"),
        ("12:00", "12:00 PM"),
        ("07:30", "7:30 AM"),
        ("19:05", "7:05 PM"),
        ("23:59", "11:59 PM"),
    ],
)
def test_format_12h(hhmm, expected):
    assert format_12h(hhmm) == expected


def test_alarm_roundtrip():
    alarm = Alarm(id=3, time="06:15", label="Gym", enabled=False, tune="tune1.mp3")
    restored = Alarm.from_dict(alarm.to_dict())
    assert restored == alarm


def test_alarm_from_dict_defaults():
    alarm = Alarm.from_dict({"id": 1, "time": "08:00"})
    assert alarm.label == ""
    assert alarm.enabled is True
    assert alarm.tune is None
