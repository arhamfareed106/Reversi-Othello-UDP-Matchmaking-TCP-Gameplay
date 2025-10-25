<!-- Copilot instructions for local workspace -->

# Quick guide for AI contributors
- Single-file `reversi.py` implements UDP matchmaking (NEW GAME:<port>) and TCP gameplay.
- Matchmaking timing is important: 5s UDP listening window, host waits 5s for TCP connect.
- Use only stdlib: `socket`, `select`, `threading`, `random`, `logging`.

Key places to edit:
- `ReversiGame` (board logic) — located near top of `reversi.py`.
- `Matchmaker.listen_for_broadcast()` and `send_broadcast()` — UDP behavior.
- `GameClient.wait_for_connection()` and `connect_to_peer()` — TCP handshake.
- `play_game()` — orchestrates move prompts, validation, and message handling.

Validation rules:
- UDP payloads must be exactly `NEW GAME:<port>`.
- TCP MOVE messages are `MOVE:row,col` with integers; program currently uses 0-based coords in messages.
- On any malformed message send `ERROR` and exit gracefully.

Testing:
- Unit tests for `ReversiGame` are under `tests/test_reversi.py`.
- Run tests from project root:

```powershell
python -m unittest discover -v
```
