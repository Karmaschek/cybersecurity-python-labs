"""Завдання 1: модель користувача, сеансу, журналу аудиту та облікового запису."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import ClassVar

PBKDF2_ITERATIONS = 600_000
SALT_SIZE_BYTES = 16
SESSION_TIMEOUT_SEC = 900
# Локальна частина: літера + ще 2..63 символи (разом 3-64); домен з крапкою.
EMAIL_PATTERN = re.compile(
    r"[A-Za-z][A-Za-z0-9_]{2,63}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
)


def utc_now() -> datetime:
    """Поточний час UTC з часовим поясом (aware datetime)."""
    return datetime.now(timezone.utc)


class User:
    """Користувач із безпечним зберіганням пароля (PBKDF2 + сіль)."""

    def __init__(
        self,
        username: str,
        email: str,
        role: str = "user",
        active: bool = True,
        password: str | None = None,
    ) -> None:
        self.username = username
        self.email = email  # піде через setter з перевіркою
        self.role = role
        self.active = active
        self.__password_hash = b""
        self.__password_salt = b""
        if password is not None:
            self.set_password(password)

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        if not isinstance(value, str) or not EMAIL_PATTERN.fullmatch(value):
            raise ValueError(f"Некоректний email: {value!r}")
        self._email = value

    def set_password(self, password: str) -> None:
        if not isinstance(password, str) or not password:
            raise ValueError("Пароль має бути непорожнім рядком")
        self.__password_salt = os.urandom(SALT_SIZE_BYTES)
        self.__password_hash = self.__derive(password, self.__password_salt)

    def check_password(self, password: str) -> bool:
        if not self.__password_hash or not isinstance(password, str):
            return False
        candidate = self.__derive(password, self.__password_salt)
        return hmac.compare_digest(candidate, self.__password_hash)

    def deactivate(self) -> None:
        self.active = False

    @staticmethod
    def __derive(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
        )

    def __str__(self) -> str:
        state = "active" if self.active else "inactive"
        return f"User({self.username}, {self.email}, role={self.role}, {state})"


class Admin(User):
    """Адміністратор: користувач (Is-A) із набором дозволів."""

    def __init__(
        self,
        username: str,
        email: str,
        password: str | None = None,
        permissions: set[str] | None = None,
        active: bool = True,
    ) -> None:
        super().__init__(
            username, email, role="admin", active=active, password=password
        )
        # новий набір для кожного об'єкта, а не змінний аргумент за замовчуванням
        self.permissions: set[str] = set(permissions) if permissions else set()

    def grant_permission(self, permission: str) -> None:
        self.permissions.add(permission)

    def revoke_permission(self, permission: str) -> None:
        self.permissions.discard(permission)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def __str__(self) -> str:
        perms = ", ".join(sorted(self.permissions)) or "none"
        return f"{super().__str__()} permissions=[{perms}]"


@dataclass
class Session:
    """Сеанс користувача: IP, час входу та остання активність (UTC)."""

    ip: str
    login_time: datetime = field(default_factory=utc_now)
    last_activity: datetime = field(default_factory=utc_now)

    def touch(self) -> None:
        self.last_activity = utc_now()

    def is_active(self, timeout_sec: int) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec має бути додатним")
        return utc_now() - self.last_activity <= timedelta(seconds=timeout_sec)


@dataclass(frozen=True)
class AuditEntry:
    """Один запис аудиту: коли, хто, що зробив."""

    timestamp: datetime
    username: str
    action: str


class AuditLog:
    """Журнал аудиту. Паролі сюди не потрапляють - лише ім'я та дія."""

    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def add_log(self, username: str, action: str) -> None:
        self.entries.append(AuditEntry(utc_now(), username, action))

    def show_all(self) -> None:
        for e in self.entries:
            print(f"{e.timestamp:%Y-%m-%d %H:%M:%S} UTC | {e.username:<8} | {e.action}")


class UserAccount:
    """Композиція: обліковий запис ВОЛОДІЄ User, Session та AuditLog (Has-A)."""

    _ALLOWED: ClassVar[dict[str, tuple[type, ...]]] = {
        "user": (User,),
        "session": (Session, type(None)),
        "audit_log": (AuditLog,),
    }

    def __init__(
        self,
        user: User,
        session: Session | None = None,
        audit_log: AuditLog | None = None,
        timeout_sec: int = SESSION_TIMEOUT_SEC,
    ) -> None:
        self.user = user
        self.session = session
        self.audit_log = audit_log if audit_log is not None else AuditLog()
        self.timeout_sec = timeout_sec

    def login(self, username: str, password: str, ip: str) -> bool:
        ok = (
            self.user.active
            and username == self.user.username
            and self.user.check_password(password)
        )
        if not ok:
            self.audit_log.add_log(username, "login_failure")
            return False
        self.session = Session(ip=ip)  # сеанс лише після успіху
        self.session.touch()
        self.audit_log.add_log(username, "login_success")
        return True

    def is_authenticated(self) -> bool:
        # лише читає стан, last_activity НЕ оновлює
        return self.session is not None and self.session.is_active(self.timeout_sec)

    def logout(self) -> None:
        if self.session is not None:
            self.audit_log.add_log(self.user.username, "logout")
            self.session = None

    def __getitem__(self, key: str):
        if key not in self._ALLOWED:
            raise KeyError(key)
        return getattr(self, key)

    def __setitem__(self, key: str, value) -> None:
        if key not in self._ALLOWED:
            raise KeyError(key)
        if not isinstance(value, self._ALLOWED[key]):
            raise TypeError(f"Невірний тип для {key!r}: {type(value).__name__}")
        setattr(self, key, value)


def run_demo() -> None:
    """Сценарій демонстрації для `python -m labs.lab02.main demo`."""
    print("=== 1. Створення об'єктів ===")
    admin = Admin("alice01", "alice_admin@example.com", password="S3cret!pass")
    account = UserAccount(admin)
    print(admin)

    print("\n=== 2. Невдалий і успішний вхід ===")
    print("Невірний пароль :", account.login("alice01", "wrong", "10.0.0.5"))
    print("Вірний пароль   :", account.login("alice01", "S3cret!pass", "10.0.0.5"))
    print("Автентифікований:", account.is_authenticated())

    print("\n=== 3. Зміна email із валідацією ===")
    admin.email = "alice_new@example.org"
    print("Новий email:", admin.email)
    try:
        admin.email = "1bad@mail"
    except ValueError as exc:
        print("ValueError:", exc)

    print("\n=== 4. Права адміністратора ===")
    admin.grant_permission("read_logs")
    admin.grant_permission("manage_users")
    admin.revoke_permission("manage_users")
    print(admin, "| read_logs:", admin.has_permission("read_logs"))

    print("\n=== 5. Доступ через [] ===")
    print(account["user"].username)
    for bad_key, bad_val in (("password_hash", None), ("user", "not a user")):
        try:
            account[bad_key] = bad_val
        except (KeyError, TypeError) as exc:
            print(type(exc).__name__, "->", exc)

    print("\n=== 6. Таймаут сеансу (імітуємо 1000 с бездіяльності) ===")
    account.session.last_activity -= timedelta(seconds=1000)
    print("Автентифікований:", account.is_authenticated())

    print("\n=== 7. Новий вхід і вихід ===")
    account.login("alice01", "S3cret!pass", "10.0.0.5")
    account.logout()
    print("Автентифікований:", account.is_authenticated())

    print("\n=== 8. Журнал аудиту ===")
    account.audit_log.show_all()
