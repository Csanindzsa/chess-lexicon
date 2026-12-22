"""Build the Anki packages from data/results.db.

usage: python export.py [OUT_DIR]
"""
import glob, json, math, os, sqlite3, sys
from zlib import crc32
import chess, chess.svg, genanki
from analyse import CORRECT_SHARE, TARGET, TRICKY_TARGET, accepted

# Never change MODEL_ID, the field list or the ID rules below: installed decks could no longer be updated.
MODEL_ID = 1766391001
FIELDS = ['ID', 'FEN', 'Result', 'Move', 'Best', 'Also', 'Note', 'Reply', 'Instead']
CSS = """
.card { font-family: system-ui, sans-serif; font-size: 20px; text-align: center; margin: 8px; }
.cl { max-width: min(92vw, 70vh, 560px); margin: 0 auto; }
.cl svg { display: block; width: 100%; height: auto; }
.cl .turn { font-weight: 700; font-size: 22px; }
.cl .line { height: 36px; line-height: 36px; margin: 2px 0 6px; white-space: nowrap; }
.cl .move { font-weight: 700; font-size: 26px; }
.cl .below { margin-top: 8px; }
"""


def model():
    pieces = ''.join('<g id="cl-%s%s">%s</g>' % ('w' if k.isupper() else 'b', k.lower(), v)
                     for k, v in chess.svg.PIECES.items())
    page = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'card.html')).read()
    front = page % dict(
        pieces=pieces, shown='{{FEN}}', move='',
        top='<div class="line">{{Note}}</div>',
        bottom='<div class="below">{{#Reply}}Find the tricky move{{/Reply}}{{^Reply}}What would you play?{{/Reply}}</div>')
    back = page % dict(
        pieces=pieces, shown='{{Result}}', move='{{Move}}',
        top='<div class="line">{{#Reply}}Tricky move: {{/Reply}}{{^Reply}}Best move: {{/Reply}}<span class="move">{{Best}}</span></div>',
        bottom='{{#Also}}<div class="below">Also accepted: <b>{{Also}}</b></div>{{/Also}}'
               '{{#Reply}}<div class="below">Correct reply: <b>{{Reply}}</b> &middot; Best move was: <b>{{Instead}}</b></div>{{/Reply}}')
    return genanki.Model(MODEL_ID, 'ChessLexicon', fields=[{'name': f} for f in FIELDS],
                         templates=[{'name': 'Position', 'qfmt': front, 'afmt': back}], css=CSS)


def band_name(band):
    return '2800+' if band == 2800 else '%04d-%04d' % (band, band + 400)


def deck_name(tricky, band, white):
    return '::'.join(['ChessLexicon'] + ['Tricky moves'] * bool(tricky) + [band_name(band), ('White' if white else 'Black') + ' to move'])


def deck_id(name):
    return (1 << 32) + crc32(name.encode())


def fields(epd, tricky, played, verify):
    """Field values for one card. python-chess rejects any illegal move here."""
    board = chess.Board(epd + ' 0 1')
    data = json.loads(verify)
    reply = instead = also = ''
    if tricky:
        first = board.parse_uci(played)
        instead = board.san(board.parse_uci(data['root'][0][0]))
    else:
        moves = [board.parse_uci(m) for m in accepted(data)]
        first, also = moves[0], ', '.join(board.san(m) for m in moves[1:])
    note = ''
    if board.has_legal_en_passant():
        them = 'Black' if board.turn else 'White'
        note = '%s just played %s' % (them, chess.square_name(board.ep_square + (-8 if board.turn else 8)))
    after = board.copy(stack=False)
    after.push(first)
    if tricky:
        reply = after.san(after.parse_uci(data['replies'][0][0]))
    key = '%s|%d' % (epd, tricky)
    return [key, epd, after.epd(en_passant='legal'), first.uci(), board.san(first), also, note, reply, instead]


def heldout():
    out = set()
    for path in glob.glob('data/cand/*.db'):
        out |= {e for e, in sqlite3.connect(path, timeout=60).execute('SELECT epd FROM candidate WHERE heldout')}
    return out


def cards():
    """Finished cards, oldest first and capped per deck, so later exports only add cards."""
    db, skip, used = sqlite3.connect('data/results.db', timeout=60), heldout(), {}
    for epd, tricky, kind, band, white, played, verify in db.execute(
            "SELECT epd, tricky, kind, band, white, played, verify FROM result WHERE status = 'ok' ORDER BY rowid"):
        share = 1 if tricky else CORRECT_SHARE if kind == 'correct' else 1 - CORRECT_SHARE
        goal = math.ceil((TRICKY_TARGET if tricky else TARGET)[band] * share / 2)
        slot = (tricky, band, white, kind)
        if epd in skip or used.get(slot, 0) >= goal:
            continue
        used[slot] = used.get(slot, 0) + 1
        yield tricky, band, white, fields(epd, tricky, played, verify)


def build(rows, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    note_type, groups = model(), {}
    # Shuffled "due" numbers let Anki mix colours when a whole band is studied.
    for due, (tricky, band, white, values) in enumerate(sorted(rows, key=lambda r: crc32(r[3][0].encode()))):
        name = deck_name(tricky, band, white)
        package = 'Tricky-moves' if tricky else band_name(band)
        decks = groups.setdefault(package, {})
        deck = decks.setdefault(name, genanki.Deck(deck_id(name), name))
        deck.add_note(genanki.Note(note_type, values, guid=genanki.guid_for('ChessLexicon', values[0]), due=due))
    counts = {}
    for package, decks in sorted(groups.items()):
        genanki.Package(list(decks.values())).write_to_file('%s/ChessLexicon-%s.apkg' % (out_dir, package))
        counts.update({n: len(d.notes) for n, d in decks.items()})
    genanki.Package([d for decks in groups.values() for d in decks.values()]).write_to_file(out_dir + '/ChessLexicon-Complete.apkg')
    return counts


if __name__ == '__main__':
    counts = build(list(cards()), sys.argv[1] if len(sys.argv) > 1 else 'dist')
    for name, n in sorted(counts.items()):
        print('%6d  %s' % (n, name))
    print('%6d  total' % sum(counts.values()))
