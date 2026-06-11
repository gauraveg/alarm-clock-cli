import pytest

from alarm_clock import __version__, commands
from alarm_clock.storage import Storage


def test_version():
    out = commands.cmd_version()
    assert __version__ in out
    assert commands.APP_NAME in out


def test_version_listed_in_help():
    assert "version" in commands.cmd_help()


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path / "alarms.json")


def test_help_lists_all_commands():
    text = commands.cmd_help()
    for name, _ in commands.COMMANDS:
        assert name in text


def test_list_empty(storage):
    assert "No alarms" in commands.cmd_list(storage)


def test_add_valid_12h_and_24h(storage):
    out1 = commands.cmd_add(storage, "7:30 AM", label="Wake up")
    out2 = commands.cmd_add(storage, "19:05")
    assert "#1" in out1 and "07:30" in out1
    assert "#2" in out2 and "19:05" in out2
    alarms = storage.load()
    assert [a.time for a in alarms] == ["07:30", "19:05"]
    assert alarms[0].label == "Wake up"


def test_add_invalid_time(storage):
    out = commands.cmd_add(storage, "25:00")
    assert out.startswith("Error")
    assert storage.load() == []


def test_list_shows_alarm(storage):
    commands.cmd_add(storage, "06:15", label="Gym")
    text = commands.cmd_list(storage)
    assert "06:15" in text
    assert "Gym" in text
    assert "beep" in text  # default tune


def test_remove(storage):
    commands.cmd_add(storage, "07:00")
    assert "Removed" in commands.cmd_remove(storage, 1)
    assert "Error" in commands.cmd_remove(storage, 1)


def test_clear(storage):
    commands.cmd_add(storage, "07:00")
    commands.cmd_add(storage, "08:00")
    assert "2" in commands.cmd_clear(storage)
    assert "No alarms to clear" in commands.cmd_clear(storage)


def test_enable_disable(storage):
    commands.cmd_add(storage, "07:00")
    assert "disabled" in commands.cmd_set_enabled(storage, 1, False)
    assert storage.get(1).enabled is False
    assert "enabled" in commands.cmd_set_enabled(storage, 1, True)
    assert storage.get(1).enabled is True


def test_enable_unknown(storage):
    assert "Error" in commands.cmd_set_enabled(storage, 99, True)


def test_edit_time_and_label(storage):
    commands.cmd_add(storage, "07:00")
    out = commands.cmd_edit(storage, 1, time_str="6:30 pm", label="Meeting")
    assert "18:30" in out
    alarm = storage.get(1)
    assert alarm.time == "18:30"
    assert alarm.label == "Meeting"


def test_edit_nothing(storage):
    commands.cmd_add(storage, "07:00")
    assert "Nothing to change" in commands.cmd_edit(storage, 1)


def test_edit_unknown(storage):
    assert "Error" in commands.cmd_edit(storage, 99, time_str="07:00")


def test_set_tune_beep_reset(storage):
    commands.cmd_add(storage, "07:00")
    out = commands.cmd_set_tune(storage, 1, beep=True)
    assert "beep" in out
    assert storage.get(1).tune is None


def test_set_tune_by_filename(storage, monkeypatch):
    monkeypatch.setattr(commands.audio, "list_tunes", lambda: ["tune1.mp3", "tune2.mp3"])
    commands.cmd_add(storage, "07:00")
    out = commands.cmd_set_tune(storage, 1, "tune2.mp3")
    assert "tune2.mp3" in out
    assert storage.get(1).tune == "tune2.mp3"


def test_set_tune_by_index(storage, monkeypatch):
    monkeypatch.setattr(commands.audio, "list_tunes", lambda: ["tune1.mp3", "tune2.mp3"])
    commands.cmd_add(storage, "07:00")
    commands.cmd_set_tune(storage, 1, "1")
    assert storage.get(1).tune == "tune1.mp3"


def test_set_tune_unknown_name(storage, monkeypatch):
    monkeypatch.setattr(commands.audio, "list_tunes", lambda: ["tune1.mp3"])
    commands.cmd_add(storage, "07:00")
    out = commands.cmd_set_tune(storage, 1, "nope.mp3")
    assert "Error" in out


def test_set_tune_listing(storage, monkeypatch):
    monkeypatch.setattr(commands.audio, "list_tunes", lambda: ["tune1.mp3", "tune2.mp3"])
    commands.cmd_add(storage, "07:00")
    out = commands.cmd_set_tune(storage, 1)
    assert "tune1.mp3" in out and "tune2.mp3" in out
