"""Judge every finished tricky move again at 10 million nodes per search and drop the ones that fail. Resumable."""
import json, multiprocessing as mp, sqlite3
import chess
import analyse
from analyse import GAP, WORKERS, outcome, search, win

NODES = 10_000_000


def holds(data):
    root, played, replies = data['root'][0], data['played'][0], data['replies']
    return (root[0] != played[0] and win(root) - win(played) <= 10 and outcome(root) == outcome(played)
            and win(replies[0]) - win(replies[1]) >= GAP)


def recheck(row):
    epd, played = row
    board, move = chess.Board(epd + ' 0 1'), chess.Move.from_uci(played)
    after = board.copy(stack=False)
    after.push(move)
    data = {'root': search(board, NODES, 1), 'played': search(board, NODES, 1, [move]),
            'replies': search(after, NODES, 2), 'nodes': NODES}
    return 'ok' if holds(data) else 'unstable', json.dumps(data), epd


if __name__ == '__main__':
    db = sqlite3.connect('data/results.db', timeout=60)
    rows = db.execute("SELECT epd, played FROM result WHERE tricky AND status = 'ok' "
                      "AND json_extract(verify, '$.nodes') IS NULL").fetchall()
    pool = mp.Pool(WORKERS, analyse.start)
    for result in pool.imap_unordered(recheck, rows):
        db.execute('UPDATE result SET status = ?, verify = ? WHERE epd = ? AND tricky', result)
        db.commit()
    pool.terminate()
    print(db.execute("SELECT status, COUNT(*) FROM result WHERE tricky AND json_extract(verify, '$.nodes') "
                     "IS NOT NULL GROUP BY 1").fetchall())
