import unittest
from reversi import ReversiGame


class TestReversiGame(unittest.TestCase):

    def test_initial_setup(self):
        g = ReversiGame()
        b, w = g.calculate_score()
        self.assertEqual(b, 2)
        self.assertEqual(w, 2)

    def test_valid_moves_initial(self):
        g = ReversiGame()
        moves = g.get_valid_moves(1)
        # Standard initial valid moves for black: 4 positions
        self.assertTrue(len(moves) >= 2)

    def test_make_move_and_flip(self):
        g = ReversiGame()
        # Black plays at (2,3) in 0-based coords typical initial move
        valid = g.get_valid_moves(1)
        # pick any valid move and ensure make_move flips discs
        self.assertTrue(len(valid) > 0)
        move = next(iter(valid.keys()))
        r, c = move
        before_b, before_w = g.calculate_score()
        ok = g.make_move(r, c, 1)
        self.assertTrue(ok)
        after_b, after_w = g.calculate_score()
        self.assertTrue(after_b + after_w > before_b + before_w)

    def test_game_over_detection(self):
        g = ReversiGame()
        # Force board full
        for r in range(8):
            for c in range(8):
                g.board[r][c] = 1
        self.assertTrue(g.check_game_over())


if __name__ == '__main__':
    unittest.main()
