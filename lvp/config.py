import os
import yaml


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config(dict):
    """Dotted-access view over the parsed YAML config."""

    def __getattr__(self, key):
        try:
            value = self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc
        if isinstance(value, dict):
            return Config(value)
        return value


def load(path=None):
    path = path or os.path.join(PROJECT_ROOT, "config.yaml")
    with open(path) as fh:
        raw = yaml.safe_load(fh)
    return Config(raw)


def abspath(cfg, key):
    """Resolve a path under cfg.paths relative to the project root."""
    return os.path.join(PROJECT_ROOT, cfg["paths"][key])


def model_entry(cfg, name):
    for entry in cfg["models"]:
        if entry["name"] == name:
            return entry
    raise KeyError(f"model {name!r} not in config")
