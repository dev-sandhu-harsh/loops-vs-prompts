from . import p, l1_selfrefine, l2_verifier, n_bestofn


def get(strategy):
    return {"P": p, "L1": l1_selfrefine, "L2": l2_verifier, "N": n_bestofn}[strategy]
