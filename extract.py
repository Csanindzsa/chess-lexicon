"""Stream a Lichess .pgn.zst and store candidate positions in SQLite. No engine is used here.

usage: python extract.py SOURCE.pgn.zst|- OUT.db [BAND ...]
With bands given, only moves by players in those rating bands are kept.
"""
import io, math, random, re, sqlite3, sys, zlib
import chess, zstandard

TAG = re.compile(r'\[(\w+) "(.*)"\]')
MOVE = re.compile(r'([KQRBNa-hO][^\s{}]*)\s*\{([^}]*)\}')
EVAL = re.compile(r'%eval (#?-?[\d.]+)')
CLOCK = re.compile(r'%clk (\d+):(\d+):(\d+)')
MIN_CLOCK = 30     # seconds left; below this a mistake says more about the clock than the position
MISTAKE = 10       # win-probability points
TRICKY = (1, 10)   # how much a tricky move may cost its player


def win(ev):
    """White's win probability (0-100) from a Lichess %eval string."""
    if ev.startswith('#'):
        return 0.0 if '-' in ev else 100.0
    return 100 / (1 + math.exp(-0.368208 * float(ev)))


def band(rating):
    return min(rating // 400 * 400, 2800)


def games(path):
    with (sys.stdin.buffer if path == '-' else open(path, 'rb')) as f:
        tags = {}
        for line in io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True), 'utf-8', errors='replace'):
            if line[0] == '[':
                if m := TAG.match(line):
                    tags[m[1]] = m[2]
            elif line[0] != '\n':
                yield tags, line
                tags = {}


def candidates(tags, movetext):
    """Yield (epd, played, kind, loss, rating, ply) for one evaluated game."""
    board = chess.Board()
    rows, before = [], win('0.2')
    for ply, (san, comment) in enumerate(MOVE.findall(movetext)):
        ev, clk = EVAL.search(comment), CLOCK.search(comment)
        white = board.turn
        epd = board.epd(en_passant='legal')
        move = board.push_san(san.rstrip('?!'))
        if ev:
            after = win(ev[1])
        elif board.is_checkmate():
            after = 100.0 if white else 0.0
        else:
            break
        h, m, s = map(int, clk.groups()) if clk else (0, 0, 0)
        loss = before - after if white else after - before
        rating = int(tags['WhiteElo' if white else 'BlackElo'])
        rows.append((epd, move.uci(), loss, rating, ply, h * 3600 + m * 60 + s >= MIN_CLOCK))
        before = after
    for i, (epd, uci, loss, rating, ply, calm) in enumerate(rows):
        if not calm:
            continue
        if loss >= MISTAKE:
            yield epd, uci, 'mistake', loss, rating, ply
        elif loss <= 1 and ply >= 6 and zlib.crc32(epd.encode()) % 20 == 0:
            yield epd, uci, 'correct', loss, rating, ply
        if TRICKY[0] < loss <= TRICKY[1] and i + 1 < len(rows) and rows[i + 1][5] and rows[i + 1][2] >= MISTAKE:
            yield epd, uci, 'tricky', loss, rating, ply


def pick(found, game):
    """A few well-separated positions per game, so no single game dominates."""
    random.Random(game).shuffle(found)
    taken = []
    for c in found:
        cap = 6 if c[4] < 800 or c[4] >= 2400 else 2
        same = [t for t in taken if (t[2] == 'tricky') == (c[2] == 'tricky')]
        if len(same) < cap and all(abs(t[5] - c[5]) >= 8 for t in same):
            taken.append(c)
    return taken


def usable(tags, movetext):
    base = tags.get('TimeControl', '-').split('+')[0]
    return ('%eval' in movetext and base.isdigit() and int(base) >= 180
            and tags.get('WhiteElo', '?').isdigit() and tags.get('BlackElo', '?').isdigit()
            and 'BOT' not in (tags.get('WhiteTitle'), tags.get('BlackTitle')))


def main(src, dst, *bands):
    bands = set(map(int, bands))
    db = sqlite3.connect(dst)
    db.execute('PRAGMA journal_mode=WAL')   # analyse.py reads while this runs
    # 2% of games are held out for the test set.
    db.execute('''CREATE TABLE IF NOT EXISTS candidate(epd TEXT, played TEXT, kind TEXT, loss REAL,
        rating INT, band INT, ply INT, game TEXT, heldout INT, PRIMARY KEY(epd, game, kind)) WITHOUT ROWID''')
    total = used = 0
    for tags, text in games(src):
        total += 1
        if not usable(tags, text):
            continue
        if bands and not bands & {band(int(tags['WhiteElo'])), band(int(tags['BlackElo']))}:
            continue
        used += 1
        game = tags['Site'].rsplit('/', 1)[-1]
        held = int(zlib.crc32(game.encode()) % 50 == 0)
        found = [c for c in candidates(tags, text) if not bands or band(c[4]) in bands]
        db.executemany('INSERT OR IGNORE INTO candidate VALUES(?,?,?,?,?,?,?,?,?)',
                       [(e, u, k, l, r, band(r), p, game, held) for e, u, k, l, r, p in pick(found, game)])
        if used % 5000 == 0:
            db.commit()
            print(total, used, flush=True)
    db.commit()
    print('games', total, 'usable', used)


if __name__ == '__main__':
    main(*sys.argv[1:])
