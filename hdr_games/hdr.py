"""Read and switch HDR with kscreen-doctor."""
import json
import subprocess

SETTINGS = ("hdr", "wcg")


class HdrError(Exception):
    pass


def _run(*args: str) -> str:
    try:
        done = subprocess.run(["kscreen-doctor", *args], capture_output=True,
                              text=True, check=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as error:
        raise HdrError(f"kscreen-doctor failed: {error}") from error
    return done.stdout


def _capable() -> dict[str, dict[str, bool]]:
    """Connected screens that support HDR. Others have no "hdr" field."""
    try:
        return {
            screen["name"]: {key: screen[key] for key in SETTINGS if key in screen}
            for screen in json.loads(_run("-j"))["outputs"]
            if screen["connected"] and screen.get("enabled", True) and "hdr" in screen
        }
    except (ValueError, KeyError, TypeError) as error:
        raise HdrError(f"kscreen-doctor gave unexpected output: {error!r}") from error


def get_state(screens: list[str] | None) -> dict[str, dict[str, bool]]:
    return {name: state for name, state in _capable().items()
            if screens is None or name in screens}


def set_state(state: dict[str, dict[str, bool]]) -> None:
    connected = _capable()
    args = [
        f"output.{name}.{key}.{'enable' if on else 'disable'}"
        for name, settings in state.items() if name in connected
        for key, on in settings.items()
    ]
    if not args:
        return
    _run(*args)
    # kscreen-doctor can exit 0 without doing anything, so read the screens back.
    now = _capable()
    for name, settings in state.items():
        for key, on in settings.items():
            if name in now and now[name].get(key, on) != on:
                raise HdrError(f"{name}: {key} did not change")
