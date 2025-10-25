
import socket
import random
import logging
import sys
import time
import select
from typing import List, Tuple, Optional, Dict

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(message)s')
LOG = logging.getLogger('reversi')


class ReversiGame:
    """Manage Reversi game state and rules for an 8x8 board."""
    DIRECTIONS = [(-1, -1), (-1, 0), (-1, 1),
                  (0, -1),           (0, 1),
                  (1, -1),  (1, 0),  (1, 1)]

    def __init__(self):
        self.board: List[List[int]] = [[0] * 8 for _ in range(8)]
        self.initialize_board()

    def initialize_board(self):
        """Set up the initial 8x8 Reversi board."""
        self.board = [[0] * 8 for _ in range(8)]
        self.board[3][3] = 2
        self.board[3][4] = 1
        self.board[4][3] = 1
        self.board[4][4] = 2

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < 8 and 0 <= c < 8

    def opponent(self, player: int) -> int:
        return 2 if player == 1 else 1

    def get_valid_moves(self, player: int) -> Dict[Tuple[int, int], List[Tuple[int, int]]]:
        """Return dict mapping (r,c) -> list of discs to flip if player moves there."""
        valid: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
        for r in range(8):
            for c in range(8):
                if self.board[r][c] != 0:
                    continue
                flips: List[Tuple[int, int]] = []
                for dr, dc in self.DIRECTIONS:
                    rr, cc = r + dr, c + dc
                    path: List[Tuple[int, int]] = []
                    while self.in_bounds(rr, cc) and self.board[rr][cc] == self.opponent(player):
                        path.append((rr, cc))
                        rr += dr
                        cc += dc
                    if path and self.in_bounds(rr, cc) and self.board[rr][cc] == player:
                        flips.extend(path)
                if flips:
                    valid[(r, c)] = flips
        return valid

    def make_move(self, row: int, col: int, player: int) -> bool:
        """Place a disc for `player` at (row, col) and flip opponent discs. Return True if valid move."""
        valid = self.get_valid_moves(player)
        if (row, col) not in valid:
            return False
        self.board[row][col] = player
        for rr, cc in valid[(row, col)]:
            self.board[rr][cc] = player
        return True

    def check_game_over(self) -> bool:
        """Return True if board full or neither player has valid moves."""
        if any(0 in row for row in self.board):
            if self.get_valid_moves(1) or self.get_valid_moves(2):
                return False
        return True

    def calculate_score(self) -> Tuple[int, int]:
        """Return (black_count, white_count)."""
        b = sum(1 for row in self.board for cell in row if cell == 1)
        w = sum(1 for row in self.board for cell in row if cell == 2)
        return b, w

    def display_board(self, highlight_moves: Optional[Dict[Tuple[int, int], List[Tuple[int, int]]]] = None):
        """Print the board; valid moves can be highlighted with ‘*’."""
        highlight_moves = highlight_moves or {}
        print('   ' + ' '.join(str(c + 1) for c in range(8)))
        for r in range(8):
            line = []
            for c in range(8):
                v = self.board[r][c]
                if (r, c) in highlight_moves:
                    line.append('*')
                elif v == 0:
                    line.append('.')
                elif v == 1:
                    line.append('B')
                else:
                    line.append('W')
            print(f'{r + 1:2} ' + ' '.join(line))


def ai_select_move(game: ReversiGame, player: int, mode: str = "greedy") -> Optional[Tuple[int, int]]:
    """Return selected move (row, col) for AI. None if no valid moves."""
    valid = game.get_valid_moves(player)
    if not valid:
        return None
    if mode == "random":
        return random.choice(list(valid.keys()))
    # greedy: maximize flips
    best_move = max(valid.items(), key=lambda kv: len(kv[1]))[0]
    return best_move


class Matchmaker:
    """Handle UDP matchmaking broadcasts for two-player mode."""
    def __init__(self, broadcast_addr: str, broadcast_port: int, timeout: float = 5.0):
        self.broadcast_addr = broadcast_addr
        self.broadcast_port = broadcast_port
        self.timeout = timeout

    def listen_for_broadcast(self) -> Optional[Tuple[str, int]]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(('', self.broadcast_port))
        except Exception:
            try:
                sock.bind((self.broadcast_addr, self.broadcast_port))
            except Exception:
                pass
        sock.setblocking(False)
        LOG.info('UDP: listening for broadcasts on %s:%d for %.1fs', self.broadcast_addr, self.broadcast_port, self.timeout)
        start = time.time()
        while time.time() - start < self.timeout:
            remaining = self.timeout - (time.time() - start)
            ready = select.select([sock], [], [], remaining)
            if ready[0]:
                try:
                    data, addr = sock.recvfrom(1024)
                except Exception:
                    continue
                try:
                    msg = data.decode('utf-8').strip()
                except Exception:
                    continue
                LOG.info('UDP: received %r from %s', msg, addr)
                if msg.startswith('NEW GAME:'):
                    try:
                        port = int(msg.split(':', 1)[1])
                        peer_ip = addr[0]
                        sock.close()
                        return peer_ip, port
                    except Exception:
                        LOG.warning('UDP: malformed NEW GAME message ignored: %r', msg)
                        continue
        sock.close()
        return None

    def send_broadcast(self, port: int):
        msg = f'NEW GAME:{port}'.encode('utf-8')
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            LOG.info('UDP: broadcasting %r to %s:%d', msg.decode(), self.broadcast_addr, self.broadcast_port)
            sock.sendto(msg, (self.broadcast_addr, self.broadcast_port))
        except Exception as e:
            LOG.error('UDP: broadcast failed: %s', e)
        finally:
            sock.close()


class GameClient:
    """TCP connection for gameplay (two-player mode)."""
    def __init__(self):
        self.sock: Optional[socket.socket] = None
        self.conn: Optional[socket.socket] = None
        self.addr: Optional[Tuple[str, int]] = None
        self._recv_buffer = b''

    def wait_for_connection(self, host: str = '', port: int = 9000, timeout: float = 5.0) -> bool:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind((host, port))
            self.sock.listen(1)
        except Exception as e:
            LOG.error('TCP: failed to bind/listen on %s:%d: %s', host, port, e)
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
            return False
        self.sock.setblocking(0)
        LOG.info('TCP: listening on %s:%d', host if host else '0.0.0.0', port)
        start = time.time()
        while time.time() - start < timeout:
            remaining = timeout - (time.time() - start)
            ready = select.select([self.sock], [], [], remaining)
            if ready[0]:
                try:
                    conn, addr = self.sock.accept()
                    self.conn = conn
                    self.addr = addr
                    LOG.info('TCP: accepted connection from %s:%d', addr[0], addr[1])
                    return True
                except Exception as e:
                    LOG.error('TCP: accept error: %s', e)
                    break
        LOG.info('TCP: no incoming connection within timeout')
        try:
            self.sock.close()
        except Exception:
            pass
        self.sock = None
        return False

    def connect_to_peer(self, ip: str, port: int, timeout: float = 5.0) -> bool:
        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.settimeout(timeout)
        LOG.info('TCP: connecting to %s:%d', ip, port)
        try:
            self.conn.connect((ip, port))
            self.conn.settimeout(None)
            self.addr = (ip, port)
            LOG.info('TCP: connected to %s:%d', ip, port)
            return True
        except Exception as e:
            LOG.error('TCP: connect failed: %s', e)
            try:
                self.conn.close()
            except Exception:
                pass
            self.conn = None
            return False

    def close(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass
        self.conn = None
        self.sock = None
        self._recv_buffer = b''

    def send_message(self, msg: str) -> bool:
        if not self.conn:
            LOG.error('TCP: no connection to send')
            return False
        try:
            data = (msg + '\n').encode('utf-8')
            self.conn.sendall(data)
            LOG.info('TCP: sent %r', msg)
            return True
        except Exception as e:
            LOG.error('TCP: send failed: %s', e)
            return False

    def receive_message(self, timeout: float = None) -> Optional[str]:
        if not self.conn:
            return None
        fd = self.conn
        if timeout is None:
            ready = select.select([fd], [], [])
        else:
            ready = select.select([fd], [], [], timeout)
        if not ready[0]:
            return None
        try:
            chunk = fd.recv(4096)
            if not chunk:
                return None
            self._recv_buffer += chunk
            if b'\n' not in self._recv_buffer:
                return None
            line, rest = self._recv_buffer.split(b'\n', 1)
            self._recv_buffer = rest
            msg = line.decode('utf-8').strip()
            LOG.info('TCP: received %r', msg)
            return msg
        except Exception as e:
            LOG.error('TCP: receive failed: %s', e)
            return None


def perform_matchmaking(broadcast_addr: str, broadcast_port: int, timeout: float =5.0) -> Tuple[str, Optional[GameClient], int, bool]:
    """Try matchmaking; returns (role, client, port, ai_mode_flag). If ai_mode_flag=True => single-player vs AI."""
    mm = Matchmaker(broadcast_addr, broadcast_port, timeout=timeout)
    reply = mm.listen_for_broadcast()
    if reply is None:
        LOG.info('Matchmaking: no UDP found; becoming PLAYER1 (host) or single-player fallback')
        # pick port
        port = random.randint(9000, 9100)
        client = GameClient()
        mm.send_broadcast(port)
        if not client.wait_for_connection(host='', port=port, timeout=timeout):
            LOG.info('No opponent connected — switching to single-player AI mode.')
            # fallback to AI
            return 'AI_PLAYER', None, port, True
        return 'PLAYER1', client, port, False
    else:
        peer_ip, peer_port = reply
        LOG.info('Matchmaking: found host at %s:%d; becoming PLAYER2', peer_ip, peer_port)
        client = GameClient()
        if not client.connect_to_peer(peer_ip, peer_port, timeout=timeout):
            LOG.error('Matchmaking: failed to connect; fallback to single-player AI')
            return 'AI_PLAYER', None, peer_port, True
        return 'PLAYER2', client, peer_port, False


def send_error_and_exit(client: Optional[GameClient], reason: str):
    if client:
        try:
            client.send_message('ERROR')
        except Exception:
            pass
        client.close()
    LOG.error('Exiting: %s', reason)
    sys.exit(1)


def validate_move_coords(r: int, c: int) -> bool:
    return 0 <= r < 8 and 0 <= c < 8


def play_game(player_num: int, client: Optional[GameClient], ai_mode: bool):
    """Main gameplay loop. player_num: 1=Black, 2=White. If ai_mode=True then you play vs AI."""
    game = ReversiGame()
    current_player = 1
    consecutive_passes = 0
    LOG.info('Game start: you are %s', 'Black (1)' if player_num == 1 else 'White (2)')

    while True:
        valid_moves = game.get_valid_moves(current_player)
        if current_player == player_num or (ai_mode and current_player != player_num):
            # display board with highlight when it's human's turn
            if current_player == player_num:
                game.display_board(highlight_moves=valid_moves)
            else:
                game.display_board()
        else:
            # opponent's turn (network peer or AI) just display board without highlight
            game.display_board()
        bscore, wscore = game.calculate_score()
        print(f'Score — Black: {bscore} White: {wscore}')

        if current_player == player_num:
            # Human turn
            if not valid_moves:
                LOG.info('No valid moves — you must PASS')
                if not ai_mode:
                    if not client: send_error_and_exit(client, 'No client connection while expected')
                    if not client.send_message('PASS'): send_error_and_exit(client, 'failed to send PASS')
                else:
                    print('You have no valid moves — PASS sent.')
                consecutive_passes += 1
            else:
                consecutive_passes = 0
                moves_list = sorted([(r + 1, c + 1) for (r, c) in valid_moves.keys()])
                print('Valid moves:', ', '.join(f'({r},{c})' for r, c in moves_list))
                while True:
                    try:
                        s = input('Your move (row,col): ').strip()
                        if ',' not in s:
                            print('Invalid format. Use row,col (e.g. 3,4)')
                            continue
                        r_s, c_s = s.split(',', 1)
                        r = int(r_s) - 1
                        c = int(c_s) - 1
                    except Exception:
                        print('Invalid input. Enter two integers like 3,4')
                        continue
                    if not validate_move_coords(r, c):
                        print('Coordinates out of range. Use 1..8 for both row and column.')
                        continue
                    if (r, c) not in valid_moves:
                        print('Invalid move. Not in valid moves list.')
                        continue
                    ok = game.make_move(r, c, current_player)
                    if not ok:
                        send_error_and_exit(client, 'local move validation failed')
                    if not ai_mode:
                        if not client.send_message(f'MOVE:{r},{c}'):
                            send_error_and_exit(client, 'failed to send MOVE')
                    print(f'You moved to ({r+1},{c+1})')
                    break
        else:
            # Opponent’s turn (network or AI)
            if ai_mode and current_player != player_num:
                # AI logic turn
                if not valid_moves:
                    print('AI has no valid moves — AI sends PASS')
                    time.sleep(1)
                    consecutive_passes += 1
                else:
                    r, c = ai_select_move(game, current_player, mode="greedy")
                    game.make_move(r, c, current_player)
                    print(f'AI moved to ({r+1},{c+1})')
                    consecutive_passes = 0
            else:
                # Network mode
                msg = client.receive_message(timeout=60.0)
                if msg is None:
                    send_error_and_exit(client, 'no message from opponent (timeout or disconnect)')
                if msg.startswith('MOVE:'):
                    try:
                        body = msg.split(':', 1)[1]
                        r_s, c_s = body.split(',', 1)
                        r = int(r_s)
                        c = int(c_s)
                    except Exception:
                        if client: client.send_message('ERROR')
                        send_error_and_exit(client, 'malformed MOVE')
                    if not validate_move_coords(r, c):
                        if client: client.send_message('ERROR')
                        send_error_and_exit(client, 'MOVE out of bounds')
                    if not game.make_move(r, c, current_player):
                        if client: client.send_message('ERROR')
                        send_error_and_exit(client, 'invalid MOVE received')
                    print(f'Opponent moved to ({r+1},{c+1})')
                    consecutive_passes = 0
                elif msg == 'PASS':
                    print('Opponent has no valid moves and passed')
                    consecutive_passes += 1
                elif msg in ('YOU WIN', 'YOU LOSE', 'DRAW'):
                    print('Game result from opponent:', msg)
                    client.close()
                    return
                elif msg == 'ERROR':
                    send_error_and_exit(client, 'opponent reported ERROR')
                else:
                    if client: client.send_message('ERROR')
                    send_error_and_exit(client, f'unrecognized message: {msg}')

        # Check end condition
        if consecutive_passes >= 2 or game.check_game_over():
            b, w = game.calculate_score()
            if b > w:
                result_for_player = 'YOU WIN' if player_num == 1 else 'YOU LOSE'
            elif w > b:
                result_for_player = 'YOU WIN' if player_num == 2 else 'YOU LOSE'
            else:
                result_for_player = 'DRAW'
            if not ai_mode:
                try:
                    client.send_message(result_for_player)
                except Exception:
                    LOG.warning('Could not send final result to peer')
            print('Game over —', result_for_player)
            if not ai_mode:
                client.close()
            return

        current_player = 2 if current_player == 1 else 1


def main():
    if len(sys.argv) != 3:
        print('Usage: python reversi.py <broadcast_address> <broadcast_port>')
        sys.exit(2)
    broadcast_addr = sys.argv[1]
    try:
        broadcast_port = int(sys.argv[2])
    except Exception:
        print('broadcast_port must be an integer')
        sys.exit(2)

    while True:
        role, client, port, ai_mode = perform_matchmaking(broadcast_addr, broadcast_port, timeout=5.0)
        if role == 'PLAYER1':
            play_game(player_num=1, client=client, ai_mode=False)
        elif role == 'PLAYER2':
            play_game(player_num=2, client=client, ai_mode=False)
        else:  # role == 'AI_PLAYER'
            # you become Black by default; AI is White
            print('Single-player vs AI mode engaged.')
            play_game(player_num=1, client=None, ai_mode=True)

        try:
            ans = input('Play again? (y/n): ').strip().lower()
        except EOFError:
            break
        if ans != 'y':
            break


if __name__ == '__main__':
    main()
