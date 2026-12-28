import chess
import random

PIECE_VALUES = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 20000
}

PIECE_NAMES_RU = {
    chess.PAWN: "пешку", chess.KNIGHT: "коня", chess.BISHOP: "слона",
    chess.ROOK: "ладью", chess.QUEEN: "ферзя", chess.KING: "короля"
}

PST_PAWN = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10,-20,-20, 10, 10,  5,
     5, -5,-10,  0,  0,-10, -5,  5,
     0,  0,  0, 24, 24,  0,  0,  0,
     5,  5, 12, 30, 30, 12,  5,  5,
    12, 12, 22, 35, 35, 22, 12, 12,
    55, 55, 55, 55, 55, 55, 55, 55,
     0,  0,  0,  0,  0,  0,  0,  0
]

PST_KNIGHT = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -30,  5, 12, 18, 18, 12,  5,-30,
    -30,  5, 18, 24, 24, 18,  5,-30,
    -30,  5, 18, 24, 24, 18,  5,-30,
    -30,  5, 12, 18, 18, 12,  5,-30,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50
]

PST_BISHOP = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  8,  0,  0,  0,  0,  8,-10,
    -10, 10, 12, 12, 12, 12, 10,-10,
    -10,  5, 12, 14, 14, 12,  5,-10,
    -10,  5, 10, 14, 14, 10,  5,-10,
    -10,  0,  8, 12, 12,  8,  0,-10,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -20,-10,-10,-10,-10,-10,-10,-20
]

PST_ROOK = [
      0,  0,  0,  8,  8,  0,  0,  0,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
     -5,  0,  0,  0,  0,  0,  0, -5,
      8, 14, 14, 14, 14, 14, 14,  8,
      0,  0,  0,  0,  0,  0,  0,  0
]

PST_QUEEN = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -10,  5,  6,  6,  6,  6,  0,-10,
      0,  0,  6,  8,  8,  6,  0, -5,
     -5,  0,  6,  8,  8,  6,  0, -5,
    -10,  0,  6,  6,  6,  6,  0,-10,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20
]

PST_KING_MID = [
     25, 35, 10,  0,  0, 10, 35, 25,
     20, 20,  0,  0,  0,  0, 20, 20,
    -10,-20,-20,-20,-20,-20,-20,-10,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30
]

PST_KING_END = [
    -40,-30,-20,-10,-10,-20,-30,-40,
    -30,-10,  0,  5,  5,  0,-10,-30,
    -20,  0, 15, 20, 20, 15,  0,-20,
    -10,  5, 20, 25, 25, 20,  5,-10,
    -10,  5, 20, 25, 25, 20,  5,-10,
    -20,  0, 15, 20, 20, 15,  0,-20,
    -30,-10,  0,  5,  5,  0,-10,-30,
    -40,-30,-20,-10,-10,-20,-30,-40
]

PST_MAP = {
    chess.PAWN: PST_PAWN, chess.KNIGHT: PST_KNIGHT,
    chess.BISHOP: PST_BISHOP, chess.ROOK: PST_ROOK, chess.QUEEN: PST_QUEEN
}

BOT_PHRASES = {
    "start": [
        "Удачи! Посмотрим, кто лучше знает дебют.",
        "Поехали! Я уже просчитал первые три варианта.",
        "Сыграем красиво. Не зевай фигуры в центре!",
    ],
    "bot_capture": [
        "Спасибо за фигуру, пригодится в хозяйстве!",
        "Вот это ты зря оставил без защиты...",
        "Забираю! Позиция становится всё интереснее.",
        "Минус одна твоя боевая единица.",
    ],
    "bot_check": [
        "Шах! Куда теперь побежит король?",
        "Осторожно, твоему королю становится тесно.",
        "Небольшой шах для проверки твоей защиты!",
    ],
    "player_good": [
        "Неплохо! Придётся подумать подольше...",
        "Хм, сильный ход. Не ожидал такого!",
        "Вижу, ты хорошо подготовился к этой партии.",
        "Интересная задумка, но у меня есть ответ.",
    ],
    "player_blunder": [
        "Ой-ой, кажется, это был подарок...",
        "Ты уверен, что хотел пойти именно так?",
        "Мой процессор улыбнулся от такого хода!",
    ],
    "bot_losing": [
        "Так, ситуация накаляется... Ищу спасение.",
        "Ты давишь, но я ещё поборюсь!",
        "Хорошая атака, но крепость пока держится.",
    ],
    "bot_winning": [
        "Перевес на моей стороне, главное не расслабляться.",
        "Мои фигуры отлично взаимодействуют!",
        "Похоже, план сработал как по нотам.",
    ],
    "normal": [
        "Укрепляю позицию и готовлю прорыв.",
        "Твой ход! Посмотрим, что ты придумаешь.",
        "Интересная позиция, всё решат детали.",
        "Перевожу фигуры на более активные поля.",
        "Контролирую центр и жду твоего ответа.",
    ]
}

def get_bot_phrase(event_type):
    pool = BOT_PHRASES.get(event_type, BOT_PHRASES["normal"])
    return random.choice(pool)

def evaluate_board(board):
    if board.is_checkmate():
        return -99999 if board.turn == chess.WHITE else 99999
    if board.is_stalemate() or board.is_insufficient_material() or board.can_claim_threefold_repetition():
        return 0
    pieces = board.piece_map()
    non_pawn = sum(PIECE_VALUES[p.piece_type] for p in pieces.values() if p.piece_type not in (chess.PAWN, chess.KING))
    is_endgame = non_pawn <= 2400
    score, w_b, b_b = 0, 0, 0
    for sq, piece in pieces.items():
        pt = piece.piece_type
        val = PIECE_VALUES[pt]
        pst = (PST_KING_END if is_endgame else PST_KING_MID) if pt == chess.KING else PST_MAP[pt]
        if piece.color == chess.WHITE:
            score += val + pst[sq]
            if pt == chess.BISHOP:
                w_b += 1
        else:
            score -= val + pst[chess.square_mirror(sq)]
            if pt == chess.BISHOP:
                b_b += 1
    if w_b >= 2:
        score += 35
    if b_b >= 2:
        score -= 35
    return score

def format_eval_text(cp_score):
    if cp_score >= 90000:
        return "+М"
    if cp_score <= -90000:
        return "-М"
    pawns = cp_score / 100.0
    return "0.0" if abs(pawns) < 0.05 else f"{pawns:+.1f}"

def _score_move(board, move):
    score = 0
    if board.is_capture(move):
        victim = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        score += 10 * (PIECE_VALUES[victim.piece_type] if victim else 100) - (PIECE_VALUES[attacker.piece_type] if attacker else 100)
    if move.promotion:
        score += PIECE_VALUES[move.promotion]
    if board.gives_check(move):
        score += 55
    if board.is_castling(move):
        score += 45
    return score

def _quiescence(board, alpha, beta, maximizing, q_depth=2):
    stand_pat = evaluate_board(board)
    if q_depth == 0:
        return stand_pat
    if maximizing:
        if stand_pat >= beta:
            return beta
        alpha = max(alpha, stand_pat)
        captures = [m for m in board.legal_moves if board.is_capture(m)]
        captures.sort(key=lambda m: _score_move(board, m), reverse=True)
        for m in captures:
            board.push(m)
            score = _quiescence(board, alpha, beta, False, q_depth - 1)
            board.pop()
            if score >= beta:
                return beta
            alpha = max(alpha, score)
        return alpha
    else:
        if stand_pat <= alpha:
            return alpha
        beta = min(beta, stand_pat)
        captures = [m for m in board.legal_moves if board.is_capture(m)]
        captures.sort(key=lambda m: _score_move(board, m), reverse=True)
        for m in captures:
            board.push(m)
            score = _quiescence(board, alpha, beta, True, q_depth - 1)
            board.pop()
            if score <= alpha:
                return alpha
            beta = min(beta, score)
        return beta

def search_best_move(board, level):
    legal = list(board.legal_moves)
    if not legal:
        return None, evaluate_board(board)
    if level == 0:
        if random.random() < 0.65:
            m = random.choice(legal)
        else:
            legal.sort(key=lambda mv: _score_move(board, mv), reverse=True)
            m = legal[0]
        b_copy = board.copy()
        b_copy.push(m)
        return m, evaluate_board(b_copy)

    depth = 2 if level == 1 else 3
    use_q = (level >= 2)
    random.shuffle(legal)
    legal.sort(key=lambda mv: _score_move(board, mv), reverse=True)
    best_move = legal[0]
    is_max = (board.turn == chess.WHITE)
    best_val = -999999 if is_max else 999999
    tt = {}

    def minimax(b, d, alpha, beta, maximizing):
        if b.is_game_over():
            return evaluate_board(b)
        key = (b._transposition_key(), d, maximizing)
        if key in tt:
            return tt[key]
        if d == 0:
            val = _quiescence(b, alpha, beta, maximizing, 2) if use_q else evaluate_board(b)
            tt[key] = val
            return val
        moves = list(b.legal_moves)
        moves.sort(key=lambda mv: _score_move(b, mv), reverse=True)
        if maximizing:
            max_eval = -999999
            for mv in moves:
                b.push(mv)
                ev = minimax(b, d - 1, alpha, beta, False)
                b.pop()
                max_eval = max(max_eval, ev)
                alpha = max(alpha, ev)
                if beta <= alpha:
                    break
            tt[key] = max_eval
            return max_eval
        else:
            min_eval = 999999
            for mv in moves:
                b.push(mv)
                ev = minimax(b, d - 1, alpha, beta, True)
                b.pop()
                min_eval = min(min_eval, ev)
                beta = min(beta, ev)
                if beta <= alpha:
                    break
            tt[key] = min_eval
            return min_eval

    alpha, beta = -999999, 999999
    for move in legal:
        board.push(move)
        val = minimax(board, depth - 1, alpha, beta, not is_max)
        board.pop()
        if is_max:
            if val > best_val:
                best_val, best_move = val, move
            alpha = max(alpha, val)
        else:
            if val < best_val:
                best_val, best_move = val, move
            beta = min(beta, val)
    return best_move, best_val

def get_best_bot_move(board, level):
    move, _ = search_best_move(board, level)
    return move

def classify_move(board_before, move):
    turn = board_before.turn
    sign = 1 if turn == chess.WHITE else -1

def search_best_move(board, level):
    legal = list(board.legal_moves)
    if not legal:
        return None, evaluate_board(board)
    if level == 0:
        if random.random() < 0.65:
            m = random.choice(legal)
        else:
            legal.sort(key=lambda mv: _score_move(board, mv), reverse=True)
            m = legal[0]
        b_copy = board.copy()
        b_copy.push(m)
        return m, evaluate_board(b_copy)

    depth = 2 if level == 1 else 3
    use_q = (level >= 2)
    random.shuffle(legal)
    legal.sort(key=lambda mv: _score_move(board, mv), reverse=True)
    best_move = legal[0]
    is_max = (board.turn == chess.WHITE)
    best_val = -999999 if is_max else 999999
    tt = {}

    def minimax(b, d, alpha, beta, maximizing):
        if b.is_game_over():
            return evaluate_board(b)
        key = (b._transposition_key(), d, maximizing)
        if key in tt:
            return tt[key]
        if d == 0:
            val = _quiescence(b, alpha, beta, maximizing, 2) if use_q else evaluate_board(b)
            tt[key] = val
            return val
        moves = list(b.legal_moves)
        moves.sort(key=lambda mv: _score_move(b, mv), reverse=True)
        if maximizing:
            max_eval = -999999
            for mv in moves:
                b.push(mv)
                ev = minimax(b, d - 1, alpha, beta, False)
                b.pop()
                max_eval = max(max_eval, ev)
                alpha = max(alpha, ev)
                if beta <= alpha:
                    break
            tt[key] = max_eval
            return max_eval
        else:
            min_eval = 999999
            for mv in moves:
                b.push(mv)
                ev = minimax(b, d - 1, alpha, beta, True)
                b.pop()
                min_eval = min(min_eval, ev)
                beta = min(beta, ev)
                if beta <= alpha:
                    break
            tt[key] = min_eval
            return min_eval

    alpha, beta = -999999, 999999
    for move in legal:
        board.push(move)
        val = minimax(board, depth - 1, alpha, beta, not is_max)
        board.pop()
        if is_max:
            if val > best_val:
                best_val, best_move = val, move
            alpha = max(alpha, val)
        else:
            if val < best_val:
                best_val, best_move = val, move
            beta = min(beta, val)
    return best_move, best_val

def get_best_bot_move(board, level):
    move, _ = search_best_move(board, level)
    return move

def classify_move(board_before, move):
    turn = board_before.turn
    sign = 1 if turn == chess.WHITE else -1

    best_move, best_white_eval = search_best_move(board_before.copy(), 1)
    if not best_move:
        best_move = move
    best_eval = best_white_eval * sign

    b_actual = board_before.copy()
    moved_piece = b_actual.piece_at(move.from_square)
    captured_piece = b_actual.piece_at(move.to_square)
    is_castle = b_actual.is_castling(move)
    is_en_passant = b_actual.is_en_passant(move)
    p_val = PIECE_VALUES.get(moved_piece.piece_type, 100) if moved_piece else 100
    is_sac = b_actual.is_attacked_by(not turn, move.to_square) and not b_actual.is_capture(move) and p_val >= 300

    san_actual = board_before.san(move)
    san_best = board_before.san(best_move)

    b_actual.push(move)
    if move == best_move:
        actual_white_eval = best_white_eval
    else:
        actual_white_eval = _quiescence(b_actual, -999999, 999999, b_actual.turn == chess.WHITE, 2)

    actual_eval = actual_white_eval * sign
    loss = max(0, best_eval - actual_eval)

    extra_tip = ""
    if is_castle:
        extra_tip = random.choice([
            " Своевременная рокировка: король укрыт, а ладья входит в бой.",
            " Отличная рокировка — теперь король в безопасности."
        ])
    elif move.promotion:
        extra_tip = " Пешка прошла весь путь и усилила вашу армию!"
    elif b_actual.is_check():
        extra_tip = random.choice([
            " Вы объявили шах и перехватили инициативу.",
            " Шах заставляет соперника тратить темп на защиту."
        ])
    elif is_en_passant:
        extra_tip = " Редкое и красивое взятие на проходе!"
    elif captured_piece:
        c_name = PIECE_NAMES_RU.get(captured_piece.piece_type, "фигуру")
        extra_tip = f" Вы выгодно забрали {c_name} соперника."
    elif moved_piece and moved_piece.piece_type in (chess.KNIGHT, chess.BISHOP) and board_before.fullmove_number <= 10:
        extra_tip = random.choice([
            " Грамотное развитие лёгкой фигуры к центру доски.",
            " Вы вовремя подключаете фигуры к борьбе за центр."
        ])
    elif move.to_square in (chess.D4, chess.E4, chess.D5, chess.E5):
        extra_tip = " Вы захватываете ключевые центральные поля."

    if b_actual.is_checkmate():
        return dict(tag="★", name="Матовый удар!", color=(129, 182, 76), best=None, eval_white=actual_white_eval,
                    comment=random.choice([
                        f"Блестящая победа! Ход {san_actual} ставит неотразимый мат.",
                        f"Финальный аккорд {san_actual} — королю соперника некуда уйти!"
                    ]))

    if is_sac and loss <= 55:
        return dict(tag="!!", name="Блестящий ход!!", color=(28, 175, 165), best=None, eval_white=actual_white_eval,
                    comment=f"Гениальная жертва {san_actual}! Вы отдаёте материал ради сокрушительной атаки.")

    if move == best_move or loss <= 30:
        phrases = [
            f"Ход {san_actual} — сильнейшее продолжение в этой позиции.{extra_tip}",
            f"Точно в цель! {san_actual} поддерживает максимальное давление.{extra_tip}",
            f"Гроссмейстерский выбор ({san_actual}).{extra_tip}"
        ]
        return dict(tag="★", name="Лучший ход", color=(129, 182, 76), best=None, eval_white=actual_white_eval,
                    comment=random.choice(phrases))

    if loss <= 85:
        return dict(tag="✓", name="Хороший ход", color=(150, 195, 95), best=best_move, eval_white=actual_white_eval,
                    comment=f"Надёжный ход {san_actual}.{extra_tip} Чуть острее было сыграть {san_best}.")

    if loss <= 185:
        return dict(tag="?!", name="Неточность", color=(240, 195, 50), best=best_move, eval_white=actual_white_eval,
                    comment=random.choice([
                        f"Неточность ({san_actual}): вы немного сбавили темп. Сильнее было {san_best}.",
                        f"Ход {san_actual} выпускает часть перевеса — тренер советует {san_best}."
                    ]))

    if loss <= 360:
        reason = "Вы упустили форсированный мат!" if best_eval >= 90000 else "Соперник получает контригру."
        return dict(tag="?", name="Ошибка", color=(235, 130, 45), best=best_move, eval_white=actual_white_eval,
                    comment=f"Ошибка ({san_actual})! {reason} Лучше было пойти {san_best}.")

    hung_tip = f"Вы подставили свою {PIECE_NAMES_RU.get(moved_piece.piece_type, 'фигуру')} под бой!" if (moved_piece and b_actual.is_attacked_by(not turn, move.to_square)) else "Вы зевнули материал или пропустили тактический удар."
    return dict(tag="??", name="Грубый зевок!", color=(225, 55, 55), best=best_move, eval_white=actual_white_eval,
                comment=f"Зевок ({san_actual})! {hung_tip} Спасал ход {san_best}.")
