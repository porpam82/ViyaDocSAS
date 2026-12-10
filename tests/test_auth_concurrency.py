"""Independent regressions for parallel online authentication resource limits."""
from concurrent.futures import ThreadPoolExecutor
import threading

import pytest

from app import auth, config, db


@pytest.fixture
def auth_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'DATA_DIR', tmp_path / 'data')
    monkeypatch.setattr(config, 'REQUIRE_EXISTING_DATA', False)
    monkeypatch.setattr(config, 'AUTH_LOGIN_MAX_ATTEMPTS', 100)
    db.init()


class ControlledVerifier:
    def __init__(self, expected):
        self.expected = expected
        self.entered = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.calls = 0

    def verify(self, _stored, _password):
        with self.lock:
            self.calls += 1
            if self.calls >= self.expected:
                self.entered.set()
        if not self.release.wait(timeout=5):
            raise AssertionError('Independent concurrency probe was not released.')
        raise auth.VerificationError('Synthetic mismatch')


def test_pending_login_reserves_account_quota_before_verification(auth_storage, monkeypatch):
    monkeypatch.setattr(config, 'AUTH_LOGIN_MAX_ATTEMPTS', 1)
    probe = ControlledVerifier(expected=1)
    monkeypatch.setattr(auth, 'HASHER', probe)
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending = executor.submit(auth.login, 'same-account', 'incorrect', 'first-peer')
        try:
            assert probe.entered.wait(timeout=3)
            user, token, retry = auth.login('same-account', 'incorrect', 'different-peer')
            assert user is None and token is None and retry > 0
            assert probe.calls == 1
        finally:
            probe.release.set()
        assert pending.result(timeout=3) == (None, None, 0)


def test_parallel_kdf_budget_is_shared_and_released(auth_storage, monkeypatch):
    probe = ControlledVerifier(expected=2)
    monkeypatch.setattr(auth, 'HASHER', probe)
    with ThreadPoolExecutor(max_workers=2) as executor:
        pending = [executor.submit(auth.login, f'account-{i}', 'incorrect', f'peer-{i}') for i in range(2)]
        try:
            assert probe.entered.wait(timeout=3)
            user, token, retry = auth.login('third-account', 'incorrect', 'third-peer')
            assert user is None and token is None and retry > 0
            assert not auth.change_password('unknown-user', 'incorrect', 'Synthetic changed password')
            assert probe.calls == 2
        finally:
            probe.release.set()
        assert all(future.result(timeout=3) == (None, None, 0) for future in pending)
    # Failed authentication must release its slot; a subsequent request runs.
    assert auth.login('fourth-account', 'incorrect', 'fourth-peer') == (None, None, 0)
    assert probe.calls == 3
