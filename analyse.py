"""Let Stockfish answer candidate positions until every deck is full. Safe to stop and restart.

usage: python analyse.py [SCALE]      SCALE 1 = full deck, 0.001 = about 100 cards
"""
import glob, json, math, multiprocessing as mp, os, sqlite3, sys
import chess, chess.engine
from zlib import crc32

SF = 'bin/stockfish/stockfish-linux-x86-64-universal'
WORKERS = 22
PROBE, SCREEN, VERIFY = 40_000, 300_000, 2_000_000      # nodes, one thread each
TOLERANCE, GAP, MAX_ANSWERS = 5, 10, 3   # win-probability percent
TARGET = {0: 5000, 400: 12000, 800: 20000, 1200: 22000, 1600: 20000, 2000: 13000, 2400: 7000, 2800: 1000}
TRICKY_TARGET = {400: 700, 800: 900, 1200: 1000, 1600: 1000, 2000: 800, 2400: 500, 2800: 100}
CORRECT_SHARE = 0.2
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}


def win(line):
    """Win probability (0-100) of the side to move for a stored line [uci, cp, mate, [w, d, l]]."""
    _, cp, mate, _ = line
    if mate is not None:
        return 100.0 if mate > 0 else 0.0
    return 100 / (1 + math.exp(-0.00368208 * cp))


def outcome(line):
    w = line[3]
    return w.index(max(w))


def accepted(lines, tolerance=TOLERANCE, gap=GAP):
    """Accepted moves, best first, or None when the position has no clear answer."""
    best = lines[0]
    if len(lines) < 2:
        return None
    if best[2] == 1:   # mate in one: only mates count
        ok = [l[0] for l in lines if l[2] == 1]
        return ok if len(ok) <= MAX_ANSWERS else None
    ok = [l[0] for l in lines if win(best) - win(l) <= tolerance and outcome(l) == outcome(best)]
    rest = [l for l in lines if l[0] not in ok]
    if len(ok) > MAX_ANSWERS or any(win(best) - win(l) < gap for l in rest):
        return None
    return ok


def castling_is_visible(board):
    """False when king and rook stand at home but the right to castle is gone."""
    for color, rank in ((chess.WHITE, 0), (chess.BLACK, 7)):
        if board.king(color) == chess.square(4, rank):
            for file in (0, 7):
                sq = chess.square(file, rank)
                if board.piece_at(sq) == chess.Piece(chess.ROOK, color) and not board.castling_rights & chess.BB_SQUARES[sq]:
                    return False
    return True


def is_simple(board, line):
    """Beginner decision: mate in one or two, or winning a loose or more valuable piece."""
    if line[2] in (1, 2):
        return True
    move = chess.Move.from_uci(line[0])
    victim = board.piece_at(move.to_square)
    if not victim or victim.piece_type == chess.PAWN:
        return False
    loose = not board.is_attacked_by(not board.turn, move.to_square)
    return loose or VALUE[victim.piece_type] > VALUE[board.piece_type_at(move.from_square)]


def offers_material(board, move):
    """After the move, can the opponent take something worth more than it costs?"""
    gained = VALUE[board.piece_type_at(move.to_square)] if board.is_capture(move) and board.piece_at(move.to_square) else 0
    b = board.copy(stack=False)
    b.push(move)
    for reply in b.legal_moves:
        if not b.piece_at(reply.to_square):
            continue
        prize = VALUE[b.piece_type_at(reply.to_square)]
        guarded = b.is_attacked_by(not b.turn, reply.to_square)
        if prize - (VALUE[b.piece_type_at(reply.from_square)] if guarded else 0) - gained >= 2:
            return True
    return False


def forks(board, move):
    """Does the moved piece attack two pieces that are loose or worth more than itself?"""
    b = board.copy(stack=False)
    b.push(move)
    worth = VALUE[b.piece_type_at(move.to_square)]
    targets = [s for s in b.attacks(move.to_square) if b.color_at(s) == b.turn and b.piece_type_at(s) != chess.PAWN
               and (VALUE[b.piece_type_at(s)] > worth or not b.is_attacked_by(b.turn, s))]
    return len(targets) >= 2


def threatens_mate(after):
    """Would the player who just moved have a forced mate if the opponent passed?"""
    if after.is_check():
        return False
    b = after.copy(stack=False)
    b.push(chess.Move.null())
    if not any(b.legal_moves):   # the pass left a stalemate: nothing to search
        return False
    mate = search(chess.Board(b.fen()), PROBE, 1)[0][2]   # a fresh board: engines cannot take a null move
    return mate is not None and 0 < mate <= 5


def retreat_or_plain_capture(board, move):
    step = chess.square_rank(move.to_square) - chess.square_rank(move.from_square)
    if (step < 0) if board.turn else (step > 0):
        return True
    victim = board.piece_at(move.to_square)
    return bool(victim) and VALUE[victim.piece_type] >= VALUE[board.piece_type_at(move.from_square)]


def search(board, nodes, multipv, moves=None):
    infos = ENGINE.analyse(board, chess.engine.Limit(nodes=nodes), multipv=multipv, root_moves=moves, game=object())
    out = []
    for i in infos:
        score, wdl = i['score'].relative, i['wdl'].relative
        out.append([i['pv'][0].uci(), score.score(), score.mate(), [wdl.wins, wdl.draws, wdl.losses]])
    return out


def start():
    global ENGINE
    ENGINE = chess.engine.SimpleEngine.popen_uci(SF, timeout=60)
    ENGINE.configure({'Threads': 1, 'Hash': 64, 'UCI_ShowWDL': True})


def best_move(board):
    first = search(board, SCREEN, 4)
    a = accepted(first)
    if not a:
        return 'unclear', first, None
    second = search(board, VERIFY, 4)
    b = accepted(second)
    # The deeper search may reorder equal moves, but not change which ones are accepted.
    return ('ok' if b and set(a) == set(b) else 'unstable'), first, second


def tricky_move(board, played):
    move = chess.Move.from_uci(played)
    if retreat_or_plain_capture(board, move):
        return 'plain', None, None
    after = board.copy(stack=False)
    after.push(move)
    if after.is_game_over():
        return 'plain', None, None
    if not (offers_material(board, move) or forks(board, move) or threatens_mate(after)):
        return 'plain', None, None

    # Cheap check first: most candidates have several good replies.
    probe = search(after, PROBE, 2)
    if len(probe) < 2 or win(probe[0]) - win(probe[1]) < GAP - 2:
        return 'unclear', {'probe': probe}, None

    def judge(nodes):
        root = search(board, nodes, 1)
        same = search(board, nodes, 1, [move])
        replies = search(after, nodes, 2)
        data = {'root': root, 'played': same, 'replies': replies}
        best = chess.Move.from_uci(root[0][0])
        cost = win(root[0]) - win(same[0])
        good = (TOLERANCE < cost <= 10 and outcome(root[0]) == outcome(same[0]) and win(same[0]) >= 25
                and best.from_square != move.from_square and best.to_square != move.to_square
                and len(replies) == 2 and win(replies[0]) - win(replies[1]) >= GAP)
        return good, data
    good, first = judge(SCREEN)
    if not good:
        return 'unclear', first, None
    good, second = judge(VERIFY)
    same_reply = second['replies'][0][0] == first['replies'][0][0]
    return ('ok' if good and same_reply else 'unstable'), first, second


def work(job):
    epd, played, kind, band, game = job
    board = chess.Board(epd + ' 0 1')
    first = second = None
    if not board.is_valid() or not castling_is_visible(board) or board.legal_moves.count() < 2:
        status = 'skipped'
    elif kind == 'tricky':
        status, first, second = tricky_move(board, played)
    else:
        status, first, second = best_move(board)
        if status == 'ok' and band == 400 and is_simple(board, second[0]):
            band = 0
    return (epd, kind == 'tricky', kind, band, board.turn, played, game, status,
            json.dumps(first), json.dumps(second))


def main(scale=1.0):
    os.makedirs('data', exist_ok=True)
    out = sqlite3.connect('data/results.db')
    out.execute('PRAGMA journal_mode=WAL')
    out.execute('''CREATE TABLE IF NOT EXISTS result(epd TEXT, tricky INT, kind TEXT, band INT, white INT,
        played TEXT, game TEXT, status TEXT, screen TEXT, verify TEXT, PRIMARY KEY(epd, tricky))''')
    pool = mp.Pool(WORKERS, start)
    while True:
        seen = set(out.execute('SELECT epd, tricky FROM result'))
        jobs = plan(out, seen, scale)
        if not jobs:
            break
        for i, row in enumerate(pool.imap_unordered(work, jobs)):
            out.execute('INSERT OR IGNORE INTO result VALUES(?,?,?,?,?,?,?,?,?,?)', row)
            if i % 200 == 0:
                out.commit()
        out.commit()
        print(dict(out.execute('SELECT status, COUNT(*) FROM result GROUP BY 1')), flush=True)
    pool.terminate()   # engine threads keep workers alive, so a plain join would wait forever


def plan(out, seen, scale):
    """Next round of jobs: for each unfilled deck, as many candidates as it probably still needs."""
    done = {}
    for tricky, band, white, kind, status, n in out.execute(
            'SELECT tricky, band, white, kind, status, COUNT(*) FROM result GROUP BY 1,2,3,4,5'):
        done[tricky, band, white, kind, status] = n
    heldout, pools = set(), {}
    for path in sorted(glob.glob('data/cand/*.db')):
        db = sqlite3.connect(path, timeout=60)
        heldout |= {e for e, in db.execute('SELECT epd FROM candidate WHERE heldout')}
        for epd, played, kind, band, game in db.execute(
                'SELECT epd, played, kind, band, game FROM candidate WHERE NOT heldout'):
            tricky = kind == 'tricky'
            if (epd, tricky) not in seen:
                pools.setdefault((tricky, band, epd.split()[1] == 'w', kind), {})[epd] = (epd, played, kind, band, game)
        db.close()
    jobs = []
    for (tricky, band, white, kind), pool in sorted(pools.items()):
        count = lambda b, *statuses: sum(n for (t, bb, w, k, s), n in done.items()
                                         if (t, bb, w, k) == (tricky, b, white, kind) and (not statuses or s in statuses))
        share = 1 if tricky else CORRECT_SHARE if kind == 'correct' else 1 - CORRECT_SHARE
        goal = lambda b: math.ceil((TRICKY_TARGET if tricky else TARGET).get(b, 0) * scale * share / 2)
        missing = goal(band) - count(band, 'ok')
        if band == 400 and not tricky:   # simple positions from this band fill the 0-400 deck
            missing = max(missing, goal(0) - count(0, 'ok'))
        if missing <= 0:
            continue
        simple = count(0, 'ok') if band == 400 and not tricky else 0
        tried, ok = count(band) + simple, count(band, 'ok')
        if band == 400 and not tricky and goal(0) - simple > goal(400) - ok:
            ok = simple
        rate = max((ok + 1) / (tried + 5), 0.002)
        n = min(math.ceil(missing / rate), max(20, int(20000 * scale)))
        free = [e for e in pool if e not in heldout]
        jobs += [pool[e] for e in sorted(free, key=lambda e: crc32(e.encode()))[:n]]
    jobs.sort(key=lambda j: crc32(j[0].encode()))
    return jobs


if __name__ == '__main__':
    main(*map(float, sys.argv[1:]))
