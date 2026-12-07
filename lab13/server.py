from . import blind
from .ballot import OPTIONS, Ballot, message


class VoteRejected(Exception):
    pass


class ElectionServer:
    def __init__(self, keys=None):
        self.keys = keys or blind.generate_keys()
        self._registered = set()
        self._issued = set()
        self._accepted = set()
        self.votes = {option: 0 for option in OPTIONS}

    @property
    def modulus(self) -> int:
        return self.keys.n

    def register(self, voter_id: str) -> None:
        self._registered.add(voter_id)

    def issue_signature(self, voter_id: str, blinded: int) -> int:
        if voter_id not in self._registered:
            raise VoteRejected(f"избиратель {voter_id} не зарегистрирован")
        # одна подпись на человека, иначе можно было бы набрать голосов за себя
        if voter_id in self._issued:
            raise VoteRejected(f"избирателю {voter_id} уже выдан бюллетень")
        if not 0 < blinded < self.modulus:
            raise VoteRejected("зашумлённое значение вне диапазона")
        self._issued.add(voter_id)
        return blind.sign(blinded, self.keys)

    def submit(self, ballot: Ballot, signature: int) -> None:
        if ballot.option not in OPTIONS:
            raise VoteRejected("неизвестный вариант ответа")
        expected = message(ballot, self.modulus)  # какой хеш обязан быть подписан
        if not blind.verify(expected, signature, self.keys):
            raise VoteRejected("подпись комиссии неверна")
        if signature in self._accepted:
            raise VoteRejected("этот бюллетень уже принят")
        self._accepted.add(signature)
        self.votes[ballot.option] += 1

    def results(self) -> dict[str, int]:
        return {name: self.votes[option] for option, name in OPTIONS.items()}

    def total(self) -> int:
        return sum(self.votes.values())
