import pytest

from app.worker import _run_profiles_independently, is_due


class FakeSavepoint:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeSession:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def begin_nested(self):
        return FakeSavepoint()

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class Profile:
    def __init__(self, profile_id):
        self.id = profile_id


def test_worker_continues_after_one_career_profile_fails():
    db = FakeSession()
    processed = []

    def processor(_db, _user_id, profile):
        processed.append(profile.id)
        if profile.id == 2:
            raise RuntimeError("simulated provider failure")
        return (profile.id * 10, profile.id)

    successful, total_found = _run_profiles_independently(
        db, 99, [Profile(1), Profile(2), Profile(3)], processor=processor
    )

    assert processed == [1, 2, 3]
    assert successful == 2
    assert total_found == 40
    assert db.commits == 2
    assert db.rollbacks == 1


def test_worker_profile_failure_does_not_prevent_later_profiles():
    db = FakeSession()
    processed = []

    def processor(_db, _user_id, profile):
        processed.append(profile.id)
        if profile.id == 1:
            raise ValueError("bad profile data")
        return (5, 1)

    successful, total_found = _run_profiles_independently(
        db, 7, [Profile(1), Profile(2)], processor=processor
    )

    assert processed == [1, 2]
    assert (successful, total_found) == (1, 5)


def test_worker_is_due_handles_naive_and_aware_timestamps():
    from datetime import datetime, timedelta, timezone

    assert is_due(None, timedelta(hours=1))
    assert is_due(datetime.now(timezone.utc) - timedelta(hours=2), timedelta(hours=1))
    assert is_due(datetime.utcnow() - timedelta(hours=2), timedelta(hours=1))


def test_retry_delay_uses_exponential_backoff_and_cap():
    from app.worker import retry_delay

    assert retry_delay(1).total_seconds() == 15 * 60
    assert retry_delay(2).total_seconds() == 30 * 60
    assert retry_delay(3).total_seconds() == 60 * 60
    assert retry_delay(20).total_seconds() == 6 * 60 * 60


def test_retry_due_respects_persisted_retry_timestamp():
    from datetime import datetime, timedelta, timezone
    from app.worker import is_retry_due

    now = datetime.now(timezone.utc)
    assert is_retry_due(None, now)
    assert not is_retry_due(now + timedelta(minutes=5), now)
    assert is_retry_due(now - timedelta(minutes=1), now)


def test_retry_due_normalizes_naive_timestamp_as_utc():
    from datetime import datetime, timedelta, timezone
    from app.worker import is_retry_due

    now = datetime.now(timezone.utc)
    assert is_retry_due(datetime.utcnow() - timedelta(minutes=2), now)
