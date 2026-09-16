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
    try:
        os.makedirs("data", exist_ok=True)
        with open("data/users.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            for user, pwd in users_list:
                try:
                    writer.writerow(create_user(user, pwd))
                except (ValueError, ValidationError) as e:
                    print(f"[!] Пропущено реєстрацію '{user}': {e}")
    except FileNotFoundError:
        print("[!] Помилка: шлях до папки data не знайдено або він недоступний.")
    except PermissionError:
        print("[!] Помилка: немає прав доступу для створення бази користувачів.")
    except OSError as e:
        print(f"[!] Системна помилка запису бази користувачів: {e}")


def read_users_db(filepath: str = "data/users.csv") -> list:
    users_db = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for row in csv.reader(f):
                if row:
                    users_db.append(row)
    except FileNotFoundError:
        print(f"[!] Помилка: файл бази даних {filepath} не знайдено.")
    except PermissionError:
        print(f"[!] Помилка: немає прав доступу до файлу {filepath}.")
    except csv.Error as e:
        print(f"[!] Помилка формату CSV у файлі {filepath}: {e}")
    except OSError as e:
        print(f"[!] Системна помилка читання файлу {filepath}: {e}")

    return users_db


def print_users_table(users_data: list):
    if not users_data:
        print("[!] База даних порожня або недоступна для виводу.")
        return

    print("\n--- Вміст бази даних users.csv ---")
    print(f"{'Username':<15} | {'Hash'}")
    print("-" * 80)
    for row in users_data:
        print(f"{row[0]:<15} | {row[1]}")
    print("-" * 80)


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

        try:
            os.makedirs("data", exist_ok=True)
            with open("data/log.json", "a", encoding="utf-8") as f:
                json.dump(log_entry, f)
                f.write("\n")
        except FileNotFoundError:
            print("[!] Помилка логування: шлях до папки data не знайдено.")
        except PermissionError:
            print(
                "[!] Помилка логування: немає прав доступу для запису файлу log.json."
            )
        except TypeError as e:
            print(f"[!] Помилка форматування JSON у логері: {e}")
        except OSError as e:
            print(f"[!] Системна помилка логування: {e}")

        return result

    return wrapper


@log_event
def login(username: str, password: str) -> bool:
    try:
        if not username or not password:
            print("[!] Логін або пароль порожні")
            return False

        users_db = read_users_db()
        if not users_db:
            return False

        target_hash = generate_hash(password, SALT)
        for u, h in users_db:
            if u == username and h == target_hash:
                return True
        return False

    except (ValueError, ValidationError) as e:
        print(f"[!] Помилка даних при спробі входу: {e}")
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

    db_data = read_users_db()
    print_users_table(db_data)

    print("\nСпроба входу (правильні дані):")
    if login("makar", "MyCyberSecPass2026"):
        print("-> Вхід успішний!")

    print("\nСпроба входу (неправильний пароль):")
    if not login("admin", "WrongPass123456"):
        print("-> Вхід заборонено!")


if __name__ == "__main__":
    main()
