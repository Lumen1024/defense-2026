from . import blind
from .ballot import OPTIONS, message, new_ballot
from .server import ElectionServer


class VotingClient:
    def __init__(self, server: ElectionServer, voter_id: str):
        self.server = server
        self.voter_id = voter_id

    def vote(self, option: int) -> dict:
        self.server.register(self.voter_id)
        keys = self.server.keys

        ballot = new_ballot(option)
        signed_message = message(ballot, keys.n)

        r = blind.pick_blinding(keys)
        blinded = blind.blind(signed_message, r, keys)  # число которое отдают комиссии
        blinded_signature = self.server.issue_signature(self.voter_id, blinded)
        signature = blind.unblind(blinded_signature, r, keys)

        if not blind.verify(signed_message, signature, keys):
            raise AssertionError("подпись не сошлась после снятия маски")

        self.server.submit(ballot, signature)
        return {
            "ballot": ballot,
            "r": r,
            "m": signed_message,
            "blinded": blinded,
            "blinded_signature": blinded_signature,
            "signature": signature,
            "option": option,
            "option_name": OPTIONS[option],
        }


def describe(info: dict) -> str:
    ballot = info["ballot"]
    return (
        f"вариант: {info['option_name']} ({info['option']}), nonce: {ballot.nonce}\n"
        f"  r  = {info['r']}\n"
        f"  m  = {info['m']}\n"
        f"  m' = {info['blinded']}\n"
        f"  s' = {info['blinded_signature']}\n"
        f"  s  = {info['signature']}"
    )
