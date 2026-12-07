import random
from typing import NamedTuple

from gen import generate_primitive_root, generate_safe_prime
from lib import (
    HASH_TITLE,
    default_signature_path,
    fast_pow_mod,
    hash_file,
    inverse,
    load_signature,
    save_signature,
)
from ui import read_int, read_path

ALGORITHM = "FIPS 186 (DSA)"
SOURCE = "files/some.txt"


class DsaKeys(NamedTuple):
    p: int
    q: int
    g: int
    x: int
    y: int


def generate_keys() -> DsaKeys:
    """Генерирует параметры и пару ключей DSA (FIPS 186)."""
    p, q = generate_safe_prime()

    # Для безопасного простого p = 2q + 1 первообразный корень имеет
    # порядок 2q, поэтому g = h^2 mod p имеет порядок q.
    h = generate_primitive_root(p)
    g = fast_pow_mod(h, 2, p)

    x = random.randint(1, q - 1)
    y = fast_pow_mod(g, x, p)

    keys = DsaKeys(p, q, g, x, y)
    print("Сгенерированы ключи DSA (FIPS 186):")
    print(f"> p = {p}\n> q = {q} (q | p-1)")
    print(f"> h = {h}, g = h^2 mod p = {g} (порядок q)")
    print(f"> x = {x} (секретный)\n> y = g^x mod p = {y} (открытый)")
    return keys


def sign_byte(message: int, keys: DsaKeys) -> tuple[int, int]:
    """Подписывает один байт хеша, возвращает пару (r, s)."""
    h = message % keys.q
    while True:
        k = random.randint(1, keys.q - 1)
        r = fast_pow_mod(keys.g, k, keys.p) % keys.q
        if r == 0:
            continue

        k_inverse = inverse(k, keys.q)
        if k_inverse is None:
            continue

        s = (k_inverse * (h + keys.x * r)) % keys.q
        if s != 0:
            return r, s


def verify_byte(
    message: int, r: int, s: int, p: int, q: int, g: int, y: int
) -> bool:
    """Проверяет подпись одного байта хеша."""
    if not 0 < r < q or not 0 < s < q:
        return False

    w = inverse(s, q)
    if w is None:
        return False

    h = message % q
    u1 = h * w % q
    u2 = r * w % q
    result = (
        fast_pow_mod(g, u1, p) * fast_pow_mod(y, u2, p) % p
    ) % q
    return result == r


def _public_key(keys: DsaKeys | None, public: dict) -> tuple[int, ...] | None:
    """Берёт открытый ключ из сеанса или из файла подписи."""
    if keys is not None:
        return keys.p, keys.q, keys.g, keys.y

    p, q, g, y = (public.get(name) for name in ("p", "q", "g", "y"))
    if (
        not all(isinstance(v, int) for v in (p, q, g, y))
        or p <= 2
        or q <= 1
        or q >= p
        or not 1 < g < p
        or not 0 < y < p
    ):
        print("Ошибка: в файле подписи некорректный открытый ключ.")
        return None
    print("Открытый ключ взят из файла подписи.")
    return p, q, g, y


def sign_file(keys: DsaKeys) -> None:
    src = read_path("Файл для подписи", SOURCE)
    try:
        digest = hash_file(src)
    except OSError as exc:
        print(f"Ошибка: не удалось прочитать {src}: {exc}")
        return

    signature = [sign_byte(byte, keys) for byte in digest]
    dst = read_path("Файл подписи", default_signature_path(src))
    try:
        save_signature(
            dst,
            ALGORITHM,
            {"p": keys.p, "q": keys.q, "g": keys.g, "y": keys.y},
            signature,
        )
    except OSError as exc:
        print(f"Ошибка: не удалось записать {dst}: {exc}")
        return

    print(f"Подписан файл: {src}")
    print(f"Подпись сохранена: {dst}")
    print(f"{HASH_TITLE}: {len(digest)} байт, каждый подписан парой (r, s).")


def verify_file(keys: DsaKeys | None) -> None:
    src = read_path("Проверяемый файл", SOURCE)
    sig_path = read_path("Файл подписи", default_signature_path(src))

    try:
        public, signature = load_signature(sig_path, ALGORITHM)
    except (OSError, ValueError) as exc:
        print(f"Ошибка: не удалось прочитать подпись {sig_path}: {exc}")
        return

    key = _public_key(keys, public)
    if key is None:
        return
    p, q, g, y = key

    try:
        digest = hash_file(src)
    except OSError as exc:
        print(f"Ошибка: не удалось прочитать {src}: {exc}")
        return

    if len(signature) != len(digest):
        print("Подпись недействительна: размер подписи не совпадает с хешем.")
        return

    for index, (byte, value) in enumerate(zip(digest, signature), start=1):
        if (
            not isinstance(value, list)
            or len(value) != 2
            or not all(isinstance(v, int) for v in value)
        ):
            print(f"Подпись недействительна: некорректная пара №{index}.")
            return
        r, s = value
        if not verify_byte(byte, r, s, p, q, g, y):
            print("Подпись недействительна: файл изменён или ключ не совпадает.")
            return

    print("Подпись действительна.")


def menu() -> int:
    print("1. Сгенерировать ключи DSA (FIPS 186)")
    print("2. Подписать файл")
    print("3. Проверить подпись")
    print("0. Выход")
    return read_int("> ")


def main() -> None:
    keys: DsaKeys | None = None
    while True:
        command = menu()
        match command:
            case 1:
                keys = generate_keys()
            case 2:
                if keys is None:
                    print("Ключи не заданы. Сначала выполните пункт 1.")
                    continue
                sign_file(keys)
            case 3:
                verify_file(keys)
            case _:
                break


if __name__ == "__main__":
    main()
