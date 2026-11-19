"""Limite des essais de connexion : par adresse, par compte, essais comptés avant la vérification."""

import logging
import threading
import time

import pytest
from fastapi.testclient import TestClient

from tests.api.test_auth import Clock
from tests.fakes import InMemoryAccounts, InMemoryWorkspaceRepository
from wiki.api.app import create_app
from wiki.api.security import LoginThrottle

WINDOW = 5 * 60


def failures(throttle, count, address="1.2.3.4", login="laurent"):
    for _ in range(count):
        assert throttle.attempt(address, login)


def test_five_failures_from_one_address_block_it():
    throttle = LoginThrottle(Clock())
    for login in ["a", "b", "c", "d", "e"]:
        assert throttle.attempt("1.2.3.4", login)

    assert not throttle.attempt("1.2.3.4", "f")
    assert throttle.attempt("5.6.7.8", "f")


def test_ten_failures_on_one_account_block_it_whatever_the_address():
    throttle = LoginThrottle(Clock())
    for n in range(10):
        assert throttle.attempt(f"10.0.0.{n}", "laurent")

    assert not throttle.attempt("10.0.1.1", "laurent")
    assert throttle.attempt("10.0.1.1", "marie")


def test_ipv6_addresses_of_the_same_connection_count_together():
    throttle = LoginThrottle(Clock())
    for n in range(5):
        assert throttle.attempt(f"2001:db8:1:2::{n + 1:x}", f"login{n}")

    assert not throttle.attempt("2001:db8:1:2:ffff::9", "autre")
    assert throttle.attempt("2001:db8:1:3::1", "autre")


def test_an_ipv4_address_seen_through_ipv6_is_the_same_address():
    throttle = LoginThrottle(Clock())
    failures(throttle, 5, address="::ffff:1.2.3.4", login="x")

    assert not throttle.attempt("1.2.3.4", "y")


def test_blocking_ends_after_the_window():
    clock = Clock()
    throttle = LoginThrottle(clock)
    for n in range(10):
        assert throttle.attempt(f"10.0.0.{n}", "laurent")
    assert not throttle.attempt("9.9.9.9", "laurent")

    clock.now += WINDOW + 1
    assert throttle.attempt("9.9.9.9", "laurent")


def test_a_success_clears_the_address_and_the_account():
    throttle = LoginThrottle(Clock())
    failures(throttle, 4)

    throttle.success("1.2.3.4", "laurent")

    failures(throttle, 5)


def test_old_failures_are_forgotten():
    clock = Clock()
    throttle = LoginThrottle(clock)
    for n in range(100):
        throttle.attempt(f"10.0.{n}.1", f"login{n}")

    clock.now += WINDOW + 1
    throttle.attempt("1.1.1.1", "x")

    assert throttle.tracked() == 1


def test_simultaneous_attempts_cannot_get_past_the_limit():
    throttle = LoginThrottle(Clock())
    allowed = []
    start = threading.Barrier(60)

    def attempt():
        start.wait()
        allowed.append(throttle.attempt("1.2.3.4", "laurent"))

    threads = [threading.Thread(target=attempt) for _ in range(60)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert allowed.count(True) == 5


class SlowAccounts(InMemoryAccounts):
    """Une vérification lente, qui note combien tournent en même temps."""

    def __init__(self) -> None:
        super().__init__({"laurent": "s3cret"})
        self._lock = threading.Lock()
        self.running = 0
        self.most = 0
        self.checked = 0

    def check(self, login: str, password: str) -> bool:
        with self._lock:
            self.running += 1
            self.checked += 1
            self.most = max(self.most, self.running)
        time.sleep(0.05)
        with self._lock:
            self.running -= 1
        return super().check(login, password)


def simultaneous_logins(accounts, count):
    client = TestClient(create_app(InMemoryWorkspaceRepository(), accounts=accounts, secret_key="k", clock=Clock()))
    start = threading.Barrier(count)
    codes = []

    def log_in():
        start.wait()
        codes.append(client.post("/api/connexion", json={"login": "laurent", "password": "faux"}).status_code)

    threads = [threading.Thread(target=log_in) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return codes


def test_simultaneous_logins_are_counted_before_the_password_is_checked():
    accounts = SlowAccounts()

    codes = simultaneous_logins(accounts, 30)

    assert sorted(codes) == [401] * 5 + [429] * 25
    assert accounts.checked == 5


def test_at_most_two_passwords_are_checked_at_the_same_time():
    accounts = SlowAccounts()

    simultaneous_logins(accounts, 5)

    assert accounts.most == 2


class Messages(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.texts: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.texts.append(record.getMessage())


@pytest.fixture
def log():
    """Les messages du journal du wiki (il n'est pas relié au journal général : voir main)."""
    messages = Messages()
    logging.getLogger("wiki").addHandler(messages)
    yield messages
    logging.getLogger("wiki").removeHandler(messages)


def test_a_failed_login_is_written_to_the_log_with_login_and_address(log):
    client = TestClient(create_app(InMemoryWorkspaceRepository(), accounts=InMemoryAccounts({}), secret_key="k", clock=Clock()))

    client.post("/api/connexion", json={"login": "laurent", "password": "faux"})

    assert log.texts == ["connexion refusée : login 'laurent' depuis testclient"]


def test_a_blocked_login_is_written_to_the_log(log):
    client = TestClient(create_app(InMemoryWorkspaceRepository(), accounts=InMemoryAccounts({}), secret_key="k", clock=Clock()))
    for _ in range(5):
        client.post("/api/connexion", json={"login": "laurent", "password": "faux"})
    log.texts.clear()

    client.post("/api/connexion", json={"login": "laurent", "password": "faux"})

    assert log.texts == ["connexion bloquée (trop d'essais) : login 'laurent' depuis testclient"]
