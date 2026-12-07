import sys

from .ballot import Ballot
from .client import VotingClient, describe
from .server import ElectionServer, VoteRejected


def show_keys(server: ElectionServer) -> None:
    keys = server.keys
    print("Ключи комиссии (RSA):")
    print(f"  p = {keys.p}")
    print(f"  q = {keys.q}")
    print(f"  n = {keys.n}")
    print(f"  e = {keys.e}")
    print("  d — секретная экспонента, известна только комиссии\n")


def run_voters(server: ElectionServer) -> dict:
    print("Голосуют три избирателя:\n")
    infos = {}
    for index, option in enumerate((1, 2, 3), start=1):
        client = VotingClient(server, f"избиратель-{index}")
        info = client.vote(option)
        infos[index] = info
        print(f"[{client.voter_id}] {describe(info)}")
        print("  проверка сервером: OK\n")
    return infos


def run_attacks(server: ElectionServer, infos: dict) -> None:
    print("Попытки нарушить протокол:\n")

    first = infos[1]
    try:
        server.submit(first["ballot"], first["signature"])
        print("  повторный бюллетень принят — ОШИБКА")
    except VoteRejected as error:
        print(f"  повторная отправка: отклонено — {error}")

    second = infos[2]
    forged = (second["signature"] + 1) % server.modulus
    try:
        server.submit(second["ballot"], forged)
        print("  поддельная подпись принята — ОШИБКА")
    except VoteRejected as error:
        print(f"  поддельная подпись: отклонено — {error}")

    # nonce тот же, вариант другой — хеш изменится, и старая подпись не подойдёт
    ballot = first["ballot"]
    other = Ballot(option=2 if ballot.option != 2 else 1, nonce=ballot.nonce)
    try:
        server.submit(other, first["signature"])
        print("  подмена варианта принята — ОШИБКА")
    except VoteRejected as error:
        print(f"  подмена варианта: отклонено — {error}")


def show_results(server: ElectionServer) -> None:
    print("\nИтоги голосования:")
    for name, count in server.results().items():
        print(f"  {name}: {count}")
    print(f"  всего голосов: {server.total()}")


def interactive(server: ElectionServer, start_index: int) -> None:
    print("\nМожно проголосовать самому. Варианты: 1 — Да, 2 — Нет, 3 — Воздержался.")
    index = start_index
    while True:
        raw = input("Ваш вариант (0 — выход): ").strip()
        if raw == "0":
            break
        if raw not in {"1", "2", "3"}:
            print("  нужен 1, 2 или 3")
            continue
        client = VotingClient(server, f"избиратель-{index}")
        index += 1
        info = client.vote(int(raw))
        print(f"  учтён голос: {info['option_name']}")
        print(f"  m' = {info['blinded']}, s = {info['signature']}")
    show_results(server)


def main() -> None:
    print("Протокол слепой подписи: анонимное голосование\n")
    server = ElectionServer()
    show_keys(server)

    infos = run_voters(server)
    run_attacks(server, infos)
    show_results(server)

    if sys.stdin.isatty():
        interactive(server, start_index=4)


if __name__ == "__main__":
    main()
