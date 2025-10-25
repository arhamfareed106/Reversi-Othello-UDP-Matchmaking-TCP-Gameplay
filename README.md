# Reversi (Othello) — UDP Matchmaking + TCP Gameplay

## Description
A command-line Reversi game implemented in Python 3. This project features a two-player mode over a local network and a single-player mode against a simple AI. It uses UDP broadcasts for automatic peer discovery and TCP for reliable gameplay communication, all with standard Python libraries.

### Features
- **Network Play:** Two players can play over a LAN.
- **Automatic Matchmaking:** The game uses UDP broadcasts to find an opponent automatically. The first player to start hosts the game, and the second player automatically connects.
- **Single-Player Fallback:** If no opponent is found within a timeout period, the game seamlessly transitions into a single-player mode against a built-in AI.
- **Simple AI:** A "greedy" AI opponent that chooses the move that flips the most pieces.
- **Standard Libraries Only:** Built using only Python's standard libraries like `socket`, `select`, and `random`.

## How to Run
1.  Navigate to the project directory in your terminal.
2.  Run the script with a broadcast address and a port number.

    ```bash
    python reversi.py <broadcast_address> <broadcast_port>
    ```

### Examples
- **For two players on the same machine:**
  Open two separate terminals and run the same command in both.
  ```bash
  python reversi.py 127.0.0.1 5000
  ```

- **For two players on the same local network (LAN):**
  Use your network's broadcast address. This is often an IP ending in `.255` (e.g., `192.168.1.255`). The universal broadcast address `255.255.255.255` may also work.
  ```bash
  # In Terminal 1 (Player 1)
  python reversi.py 192.168.1.255 5000

  # In Terminal 2 (Player 2, on another computer)
  python reversi.py 192.168.1.255 5000
  ```

The first instance to run will listen for an opponent. The second instance will discover the first and connect. If the first instance doesn't find an opponent after 5 seconds, it will switch to single-player mode against the AI.

## Requirements
- Python 3.11+
- Runs on same LAN or localhost

## Code Structure

The entire logic is contained within `reversi.py`.

### `ReversiGame` Class
This class encapsulates all the game logic and state. It is completely independent of the networking or UI code.
- `board`: An 8x8 list of lists representing the game board (`0`=empty, `1`=Black, `2`=White).
- `initialize_board()`: Sets up the classic four-piece starting position.
- `get_valid_moves(player)`: The core logic engine. It checks the entire board and returns a dictionary of all possible moves for a given player. The dictionary keys are `(row, col)` tuples, and the values are lists of opponent pieces that would be flipped by that move.
- `make_move(row, col, player)`: Validates a move and, if legal, places the new piece and flips the opponent's pieces.
- `check_game_over()`: Determines if the game has ended (either the board is full or no player has a valid move).
- `calculate_score()`: Counts the number of black and white pieces on the board.

### `Matchmaker` Class
Handles the UDP peer discovery process.
- `listen_for_broadcast()`: Opens a UDP socket to listen for a `NEW GAME:<port>` message from a potential host. It has a configurable timeout.
- `send_broadcast(port)`: Opens a UDP socket and sends a `NEW GAME:<port>` broadcast message to the network to announce a new game is being hosted on the given TCP port.

### `GameClient` Class
Manages the TCP connection for gameplay communication.
- `wait_for_connection(port)`: For the host (Player 1). It binds to a TCP port and waits for an incoming connection from Player 2.
- `connect_to_peer(ip, port)`: For the client (Player 2). It connects to the host's IP and port discovered during matchmaking.
- `send_message(msg)` and `receive_message()`: Handle sending and receiving newline-terminated UTF-8 strings over the TCP socket. `receive_message` uses a buffer to handle partial messages.

### Core Functions
- `perform_matchmaking(...)`: Orchestrates the startup sequence. It first tries to listen for a game. If none is found, it becomes the host, broadcasts its own game, and waits for a connection. If a connecting player doesn't appear in time, it triggers the single-player AI mode.
- `play_game(...)`: The main game loop. It manages turns, gets player input, calls the AI, and handles network messages (`MOVE:r,c`, `PASS`, `ERROR`). It uses the `ReversiGame` class to update state and checks for game-over conditions.
- `ai_select_move(...)`: A simple AI that selects a move. In its "greedy" mode, it chooses the valid move that flips the maximum number of opponent pieces.

## Network Protocol

1.  **Matchmaking (UDP)**: A player broadcasts a `NEW GAME:<port>` message on the specified UDP broadcast address and port. Other players listen for this message.
2.  **Connection (TCP)**: The listening player (Player 2) receives the UDP message, extracts the host's IP and TCP port, and establishes a TCP connection.
3.  **Gameplay (TCP)**: All subsequent gameplay communication happens over the TCP connection using simple string messages:
    - `MOVE:r,c`: A player makes a move at the 0-indexed `(row, col)`.
    - `PASS`: A player has no valid moves and must pass their turn.
    - `ERROR`: A player received an invalid message or detected an invalid game state. The connection is terminated.
    - `YOU WIN` / `YOU LOSE` / `DRAW`: Sent at the end of the game to declare the result.

## Testing
Unit tests for the `ReversiGame` logic are available in `tests/test_reversi.py`. You can run them from the project root directory:
```powershell
python -m unittest discover -v
```

## Files
- reversi.py — Main program
- `tests/test_reversi.py` — Unit tests for the game logic
- demo_video.mp4 — Recorded demonstration
- (optional) Wireshark_Capture.pcapng — Network packet trace

## AI Usage Statement
No generative AI used in code implementation.
# Reversi-Othello-UDP-Matchmaking-TCP-Gameplay
