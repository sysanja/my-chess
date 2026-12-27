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
            val = PIECE_VALUES[p.piece_type] + (15 if sq in [chess.D4, chess.E4, chess.D5, chess.E5] else 0)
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
            best_val, best_move = val, move
    return best_move

def classify_move(board_before, move):
    """Оценивает ход и возвращает словарь с разметкой и комментарием тренера."""
    turn = board_before.turn
    sign = 1 if turn == chess.WHITE else -1

    best_move = get_best_bot_move(board_before.copy(), 2)
    if not best_move:
        best_move = move

    b_best = board_before.copy()
    b_best.push(best_move)
    best_eval = evaluate_board(b_best) * sign

    b_actual = board_before.copy()
    piece = b_actual.piece_at(move.from_square)
    p_val = PIECE_VALUES.get(piece.piece_type, 100) if piece else 100
    is_sac = b_actual.is_attacked_by(not turn, move.to_square) and not b_actual.is_capture(move) and p_val >= 300

    b_actual.push(move)
    actual_eval = evaluate_board(b_actual) * sign
    loss = max(0, best_eval - actual_eval)

    san_actual = board_before.san(move)
    san_best = board_before.san(best_move)

    if b_actual.is_checkmate():
        return {"tag": "★", "name": "Идеальный (Мат!)", "color": (129, 182, 76), "best": None,
                "comment": f"Блестящее завершение! Ход {san_actual} ставит неотразимый мат."}

    if is_sac and loss <= 40:
        return {"tag": "!!", "name": "Изумрудный ход!!", "color": (28, 175, 165), "best": None,
                "comment": f"Гениальная жертва {san_actual}! Вы отдаёте материал ради решающей атаки."}

    if move == best_move or loss <= 25:
        return {"tag": "★", "name": "Идеальный ход", "color": (129, 182, 76), "best": None,
                "comment": f"Ход {san_actual} — сильнейшее продолжение в этой позиции."}

    if loss <= 85:
        return {"tag": "✓", "name": "Хороший ход", "color": (150, 195, 95), "best": best_move,
                "comment": f"Неплохой ход {san_actual}, хотя {san_best} давал чуть больше активности."}

    if loss <= 190:
        return {"tag": "?!", "name": "Неточность", "color": (240, 195, 50), "best": best_move,
                "comment": f"Неточность ({san_actual}). Вы упустили инициативу — лучше было пойти {san_best}."}

    if loss <= 380:
        return {"tag": "?", "name": "Ошибка", "color": (235, 130, 45), "best": best_move,
                "comment": f"Ошибка ({san_actual})! Вы теряете позицию. Тренер советует ход {san_best}."}

    return {"tag": "??", "name": "Зевок!", "color": (225, 55, 55), "best": best_move,
            "comment": f"Грубый зевок ({san_actual})! Вы теряете материал. Спасал ход {san_best}."}
