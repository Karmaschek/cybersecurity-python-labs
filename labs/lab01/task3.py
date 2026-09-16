import csv
import hashlib
import json
import os
from datetime import datetime, timezone

from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

SALT = "00009"
print(f"Студент: {STUDENT_NAME} | Група: {GROUP_NAME} | Варіант: {VARIANT_NUMBER}\n")


class ValidationError(Exception):
    """Власний клас винятку для помилок валідації."""


def generate_hash(password: str, salt: str = "00000") -> str:
    if not password or not salt:
        raise ValueError("Пароль або сіль не можуть бути порожніми")

    # мінімальна довжина пароля - 13
    if len(password) < 13:
        raise ValidationError("Пароль занадто короткий (мінімум 13 символів)")

    combined = (password + salt).encode("utf-8")
    return hashlib.sha224(combined).hexdigest()


def create_user(username, password):
    return username, generate_hash(password, SALT)


def create_users(users_list):
    # Ця функція працює з файлами і записом, тому ловимо помилки тут
    try:
        os.makedirs("data", exist_ok=True)
        with open("data/users.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            for user, pwd in users_list:
                try:
                    writer.writerow(create_user(user, pwd))
                except (ValueError, ValidationError) as e:
                    print(f"[!] Пропущено реєстрацію '{user}': {e}")
    except PermissionError:
        print("[!] Помилка: немає прав доступу для створення бази користувачів.")
    except OSError as e:
        print(f"[!] Помилка запису бази користувачів: {e}")


def log_event(func):
    def wrapper(username, password):
        result = func(username, password)
        status = "success" if result else "failure"

        log_entry = {
            "event": "login",
            "user": username,
            "result": status,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "args": [],
            "kwargs": {},
        }

        # Камера теж має вміти обробляти власні поломки
        try:
            os.makedirs("data", exist_ok=True)
            with open("data/log.json", "a", encoding="utf-8") as f:
                json.dump(log_entry, f)
                f.write("\n")
        except OSError as e:
            print(f"[!] Увага: Не вдалося записати лог події. {e}")

        return result

    return wrapper


@log_event
def login(username: str, password: str) -> bool:
    # Функція входу сама ловить проблеми з файлами чи валідацією
    try:
        if not username or not password:
            print("[!] Логін або пароль порожні")
            return False

        users_db = []
        with open("data/users.csv", "r", encoding="utf-8") as f:
            for row in csv.reader(f):
                if row:
                    users_db.append(row)

        target_hash = generate_hash(password, SALT)
        for u, h in users_db:
            if u == username and h == target_hash:
                return True
        return False

    except FileNotFoundError:
        print("[!] Помилка: файл бази даних users.csv не знайдено.")
        return False
    except (ValueError, ValidationError) as e:
        print(f"[!] Помилка даних при спробі входу: {e}")
        return False
    except OSError as e:
        print(f"[!] Системна помилка при читанні бази: {e}")
        return False


def main():
    users_to_register = (
        ("admin", "SuperSecretPass123"),
        ("makar", "MyCyberSecPass2026"),
        ("lukian", "SecureTrip2026_!!"),
        ("anya", "HappyBirthdayAnya"),
        ("taya", "AnotherStrongPass"),
        ("igor", "IgorSecurePassword"),
        ("maxon", "MaxonTestPass2026"),
        ("guest", "GuestAccountPass!!"),
        ("test_user", "TestingPass123456"),
        ("student", "PolytechnicStudent"),
    )

    print("Створення бази користувачів...")
    create_users(users_to_register)

    print("\n--- Вміст бази даних users.csv ---")
    try:
        print(f"{'Username':<15} | {'Hash'}")
        print("-" * 80)
        with open("data/users.csv", "r", encoding="utf-8") as f:
            for row in csv.reader(f):
                if row:
                    print(f"{row[0]:<15} | {row[1]}")
        print("-" * 80)
    except FileNotFoundError:
        print("[!] Неможливо вивести базу: файл відсутній.")

    print("\nСпроба входу (правильні дані):")
    if login("makar", "MyCyberSecPass2026"):
        print("-> Вхід успішний!")

    print("\nСпроба входу (неправильний пароль):")
    if not login("admin", "WrongPass123456"):
        print("-> Вхід заборонено!")


if __name__ == "__main__":
    main()
