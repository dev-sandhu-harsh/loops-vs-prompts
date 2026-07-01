def estimate_tokens(messages, chars_per_token):
    return sum(len(m["content"]) for m in messages) / chars_per_token


def fit(messages, cfg):
    """Keep system + task and the most recent turns within num_ctx.

    Drops the oldest refinement turn pairs first. Returns (messages, dropped_rounds).
    """
    num_ctx = cfg["decoding"]["num_ctx"]
    reserve = cfg["context"]["reserve_completion_tokens"]
    cpt = cfg["context"]["chars_per_token_estimate"]
    budget = num_ctx - reserve

    msgs = list(messages)
    dropped = 0
    while estimate_tokens(msgs, cpt) > budget and len(msgs) > 3:
        del msgs[2:4]
        dropped += 1
    return msgs, dropped
