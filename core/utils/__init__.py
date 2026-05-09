import importlib

_errors = []
__all__ = []


def _safe_bind(module_name, symbol, alias=None):
    name = alias or symbol
    try:
        module = importlib.import_module(module_name, package=__package__)
        globals()[name] = getattr(module, symbol)
        __all__.append(name)
    except Exception as exc:  # pragma: no cover - bootstrap guard
        _errors.append((f"{module_name}:{symbol}", exc))


class _MissingSymbol:
    def __init__(self, qualified_name, error):
        self.qualified_name = qualified_name
        self.error = error

    def __call__(self, *args, **kwargs):
        raise ImportError(
            f"Missing dependency for {self.qualified_name}: {self.error}"
        ) from self.error

    def __getattr__(self, item):
        raise ImportError(
            f"Missing dependency for {self.qualified_name}: {self.error}"
        ) from self.error


_safe_bind(".ask_gpt", "ask_gpt")
_safe_bind(".decorator", "except_handler")
_safe_bind(".decorator", "check_file_exists")
_safe_bind(".config_utils", "load_key")
_safe_bind(".config_utils", "update_key")
_safe_bind(".config_utils", "get_joiner")
_safe_bind(".config_utils", "get_ffmpeg_executable")
_safe_bind("rich", "print", alias="rprint")

# Ensure symbols exist so `from core.utils import *` never fails at import time
# due to missing attributes listed in __all__.
for _name in (
    "ask_gpt",
    "except_handler",
    "check_file_exists",
    "load_key",
    "update_key",
    "get_joiner",
    "get_ffmpeg_executable",
    "rprint",
):
    if _name not in globals():
        # locate the original error for this name if present
        _error = next((err for key, err in _errors if key.endswith(f":{_name}") or key.startswith("rich")), None)
        globals()[_name] = _MissingSymbol(f"core.utils.{_name}", _error or RuntimeError("unknown import error"))
        if _name not in __all__:
            __all__.append(_name)

if _errors:
    for _target, _exc in _errors:
        print(f"[core.utils] optional import failed: {_target}: {_exc}")
