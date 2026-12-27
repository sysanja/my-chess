import chess
import random

PIECE_VALUES = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000
}

def evaluate_board(board):
    if board.is_checkmate():
        return -99999 if board.turn == chess.WHITE else 99999
    if board.is_stalemate() or board.is_insufficient_material():
        return 0
    score = 0
    for sq in chess.SQUARES:
        p = board.piece_at(sq)
        if p:
            val = PIECE_VALUES[p.piece_type]
            score += val if p.color == chess.WHITE else -val
    return score

def get_best_bot_move(board, depth):
    legal = list(board.legal_moves)
    if not legal:
        return None
    if depth == 0:
        return random.choice(legal)
    
    random.shuffle(legal)
    best_move = legal[0]
    is_max = (board.turn == chess.WHITE)
    best_val = -999999 if is_max else 999999

    def minimax(b, d, alpha, beta, maximizing):
        if d == 0 or b.is_game_over():
            return evaluate_board(b)
        moves = list(b.legal_moves)
        if maximizing:
            max_eval = -999999
            for m in moves:
                b.push(m)
                ev = minimax(b, d - 1, alpha, beta, False)
                b.pop()
                max_eval = max(max_eval, ev)
                alpha = max(alpha, ev)
                if beta <= alpha:
                    break
            return max_eval
        else:
            min_eval = 999999
            for m in moves:
                b.push(m)
                ev = minimax(b, d - 1, alpha, beta, True)
                b.pop()
                min_eval = min(min_eval, ev)
                beta = min(beta, ev)
                if beta <= alpha:
                    break
            return min_eval

    for move in legal:
        board.push(move)
        val = minimax(board, depth - 1, -999999, 999999, not is_max)
        board.pop()
        if (is_max and val > best_val) or (not is_max and val < best_val):
            best_val = val
            best_move = move
    return best_move
