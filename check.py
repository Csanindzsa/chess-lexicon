"""Independent check: re-search random finished cards ten times deeper.

usage: python check.py [CARDS] [WORKERS]
"""
import json, multiprocessing as mp, sqlite3, sys
import chess
import analyse

DEEP = 20_000_000


def check(row):
    epd, verify = row
    board, card = chess.Board(epd + ' 0 1'), analyse.accepted(json.loads(verify))
    deep = analyse.search(board, DEEP, 4)
    best = analyse.win(deep[0])
    score = {l[0]: analyse.win(l) for l in deep}
    # Loss of the main answer; a move outside the deep top four counts as worse than the fourth.
    loss = best - score.get(card[0], analyse.win(deep[-1]))
    return epd, loss, set(analyse.accepted(deep) or []) == set(card), card


if __name__ == '__main__':
    n, workers = (list(map(int, sys.argv[1:])) + [100, 2][len(sys.argv) - 1:])
    db = sqlite3.connect('data/results.db', timeout=60)
    rows = db.execute("SELECT epd, verify FROM result WHERE status='ok' AND NOT tricky ORDER BY random() LIMIT ?", (n,)).fetchall()
    with mp.Pool(workers, analyse.start) as pool:
        got = pool.map(check, rows, chunksize=1)
    for epd, loss, same, card in got:
        if loss > analyse.TOLERANCE or not same:
            print('%5.1f%% lost, same answers: %s  %s  %s' % (loss, same, card, epd))
    print('cards %d | main answer still accepted %d | identical answer list %d' % (
        n, sum(l <= analyse.TOLERANCE for _, l, _, _ in got), sum(s for _, _, s, _ in got)))
