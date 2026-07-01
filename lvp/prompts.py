import os

_CACHE = {}


def load(prompts_dir, name):
    if name not in _CACHE:
        with open(os.path.join(prompts_dir, name + ".txt")) as fh:
            _CACHE[name] = fh.read().rstrip("\n")
    return _CACHE[name]


def render(template, **kw):
    out = template
    for key, value in kw.items():
        out = out.replace("<<" + key + ">>", str(value))
    return out
