from . import gsm8k, humaneval, extraction


def get_adapter(task, cfg):
    if task == "humaneval":
        return humaneval.Adapter(cfg)
    if task == "gsm8k":
        return gsm8k.Adapter(cfg)
    if task == "extraction":
        return extraction.Adapter(cfg)
    raise KeyError(f"unknown task {task!r}")
