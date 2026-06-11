import pytest

from alarm_clock.storage import Storage


@pytest.fixture
def storage(tmp_path):
    return Storage(tmp_path / "alarms.json")


def test_load_empty_when_missing(storage):
    assert storage.load() == []


def test_add_assigns_sequential_ids(storage):
    a = storage.add("07:00")
    b = storage.add("08:00")
    assert a.id == 1
    assert b.id == 2
    assert [x.time for x in storage.load()] == ["07:00", "08:00"]


def test_get(storage):
    storage.add("07:00")
    found = storage.get(1)
    assert found is not None and found.time == "07:00"
    assert storage.get(999) is None


def test_remove_only_target(storage):
    storage.add("07:00")
    storage.add("08:00")
    assert storage.remove(1) is True
    remaining = storage.load()
    assert [x.id for x in remaining] == [2]
    assert storage.remove(1) is False  # already gone


def test_ids_stay_stable_after_removal(storage):
    storage.add("07:00")  # id 1
    storage.add("08:00")  # id 2
    storage.remove(1)
    c = storage.add("09:00")  # should be id 3, not reuse 1
    assert c.id == 3


def test_update(storage):
    storage.add("07:00")
    alarm = storage.get(1)
    alarm.time = "06:30"
    alarm.enabled = False
    assert storage.update(alarm) is True
    reloaded = storage.get(1)
    assert reloaded.time == "06:30"
    assert reloaded.enabled is False


def test_clear(storage):
    storage.add("07:00")
    storage.add("08:00")
    assert storage.clear() == 2
    assert storage.load() == []


def test_persists_across_instances(tmp_path):
    path = tmp_path / "alarms.json"
    Storage(path).add("07:00")
    assert [a.time for a in Storage(path).load()] == ["07:00"]
