import random
from typing import NamedTuple

from gen import generate_prime_pair
from lib import fast_pow_mod, inverse

E = 65537


class RsaKeys(NamedTuple):
    p: int
    q: int
    n: int
    e: int
    d: int


def generate_keys(low: int = 10**6, high: int = 10**9) -> RsaKeys:
    while True:
        p, q = generate_prime_pair(low, high)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        d = inverse(E, phi)
        if d is None:
            continue
        return RsaKeys(p=p, q=q, n=p * q, e=E, d=d)


def pick_blinding(keys: RsaKeys) -> int:
    # r должно быть взаимно простым с n, иначе не существует r^-1
    while True:
        r = random.randint(2, keys.n - 1)
        if inverse(r, keys.n) is not None:
            return r


def blind(message: int, r: int, keys: RsaKeys) -> int:
    return message * fast_pow_mod(r, keys.e, keys.n) % keys.n


def sign(blinded: int, keys: RsaKeys) -> int:
    # подпись — это возведение в d, а d знает только комиссия
    return fast_pow_mod(blinded, keys.d, keys.n)


def unblind(signed_blinded: int, r: int, keys: RsaKeys) -> int:
    # (m * r^e)^d * r^-1 = m^d, поэтому маску снимаем уже после подписи
    return signed_blinded * inverse(r, keys.n) % keys.n


def verify(message: int, signature: int, keys: RsaKeys) -> bool:
    return fast_pow_mod(signature, keys.e, keys.n) == message % keys.n
