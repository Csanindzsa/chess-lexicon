import json
import chess
from anki.collection import Collection, ImportAnkiPackageOptions, ImportAnkiPackageRequest
from export import build, fields


def line(uci, cp=300):
    return [uci, cp, None, [900, 100, 0]]


def card(fen, *moves):
    return fields(chess.Board(fen).epd(en_passant='legal'), 0, moves[0], json.dumps([line(m) for m in moves] + [line('a1a1', -900)]))


def test_special_moves():
    # fen, move, SAN, piece placement afterwards
    cases = [
        ('4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1', 'e1g1', 'O-O', '4k3/8/8/8/8/8/8/R4RK1'),
        ('4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1', 'e1c1', 'O-O-O', '4k3/8/8/8/8/8/8/2KR3R'),
        ('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1', 'e5d6', 'exd6', '4k3/8/3P4/8/8/8/8/4K3'),
        ('8/P6k/8/8/8/8/8/K7 w - - 0 1', 'a7a8q', 'a8=Q', 'Q7/7k/8/8/8/8/8/K7'),
        ('8/P1k5/8/8/8/8/8/K7 w - - 0 1', 'a7a8n', 'a8=N+', 'N7/2k5/8/8/8/8/8/K7'),
        ('6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1', 'a1a8', 'Ra8#', 'R5k1/5ppp/8/8/8/8/8/4K3'),
        ('4k3/8/8/8/8/5N2/8/1N2K3 w - - 0 1', 'b1d2', 'Nbd2', '4k3/8/8/8/8/5N2/3N4/4K3'),
    ]
    for fen, uci, san, after in cases:
        f = card(fen, uci)
        assert (f[4], f[2].split()[0]) == (san, after)


def test_en_passant_note_and_alternatives():
    f = card('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1', 'e5d6', 'e1d2')
    assert f[6] == 'Black just played d5' and f[5] == 'Kd2'


def load(col, path):
    return col.import_anki_package(ImportAnkiPackageRequest(package_path=str(path), options=ImportAnkiPackageOptions()))


def test_update_keeps_reviews_and_mixes_colours(tmp_path):
    whites = [(0, 800, 1, card('4k3/8/8/8/8/8/P7/%dK%d w - - 0 1' % (i, 7 - i), 'a2a3')) for i in range(1, 7)]
    blacks = [(0, 800, 0, card('%dk%d/p7/8/8/8/8/8/4K3 b - - 0 1' % (i, 7 - i), 'a7a6')) for i in range(1, 7)]
    build(whites + blacks, str(tmp_path / 'v1'))
    col = Collection(str(tmp_path / 'c.anki2'))
    load(col, tmp_path / 'v1/ChessLexicon-0800-1200.apkg')
    assert col.card_count() == 12
    col.decks.select(col.decks.id('ChessLexicon::0800-1200'))
    c = col.sched.getCard()
    c.start_timer()
    col.sched.answerCard(c, 3)
    before = [tuple(r) for r in col.db.all('select id, cid, ease from revlog')]
    state = col.db.first('select type, queue, due, reps from cards where id = ?', c.id)

    changed = [(t, b, w, v[:5] + ['CHANGED'] + v[6:]) for t, b, w, v in whites + blacks]
    extra = [(0, 800, 1, card('4k3/8/8/8/8/8/1P6/4K3 w - - 0 1', 'b2b3'))]
    import time
    time.sleep(1.1)    # Anki compares modification times in seconds
    build(changed + extra, str(tmp_path / 'v2'))
    load(col, tmp_path / 'v2/ChessLexicon-0800-1200.apkg')
    assert col.card_count() == 13
    assert [tuple(r) for r in col.db.all('select id, cid, ease from revlog')] == before
    assert col.db.first('select type, queue, due, reps from cards where id = ?', c.id) == state
    assert 'CHANGED' in col.get_card(c.id).note().fields
    col.close()
