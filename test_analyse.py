import chess
from analyse import accepted, castling_is_visible, forks, is_simple, offers_material, retreat_or_plain_capture, threatens_mate

WIN, DRAW, LOSS = [900, 100, 0], [50, 900, 50], [0, 100, 900]


def test_accepts_equal_moves_and_needs_a_gap():
    assert accepted([['a', 30, None, DRAW], ['b', 10, None, DRAW], ['c', -150, None, DRAW]]) == ['a', 'b']
    assert accepted([['a', 30, None, DRAW], ['b', -50, None, DRAW]]) is None          # grey zone
    assert accepted([[m, 30, None, DRAW] for m in 'abcd']) is None                    # too many answers
    assert accepted([['a', 30, None, DRAW]]) is None


def test_never_accepts_a_different_outcome():
    assert accepted([['a', 120, None, WIN], ['b', 100, None, DRAW]]) is None


def test_mate_in_one_only_accepts_mates():
    assert accepted([['a', None, 1, WIN], ['b', 900, None, WIN]]) == ['a']


def test_castling_visibility():
    assert castling_is_visible(chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1'))
    assert not castling_is_visible(chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQk - 0 1'))
    assert castling_is_visible(chess.Board('4k3/8/8/8/8/8/8/R4K1R w - - 0 1'))


def test_simple_and_tricky_shapes():
    b = chess.Board('4k3/8/8/3q4/8/8/3R4/4K3 w - - 0 1')
    assert is_simple(b, ['d2d5', 900, None, WIN])
    b = chess.Board('4k3/2p5/3p4/8/4N3/8/8/4K3 w - - 0 1')
    assert offers_material(b, chess.Move.from_uci('e4d6'))            # knight for a pawn
    assert not offers_material(b, chess.Move.from_uci('e4f2'))
    assert retreat_or_plain_capture(b, chess.Move.from_uci('e4f2'))


def test_fork():
    b = chess.Board('r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1')
    assert forks(b, chess.Move.from_uci('d5c7'))
    assert not forks(b, chess.Move.from_uci('d5f4'))


def test_no_mate_threat_when_a_pass_leaves_no_moves():
    after = chess.Board('8/8/8/8/8/5k2/5p2/5K2 b - - 0 1')   # if Black passed, White would be stalemated
    assert threatens_mate(after) is False


def test_deep_check_rejects_a_changed_result():
    from recheck_tricky import holds
    data = {'root': [['a', 120, None, WIN]], 'played': [['b', 60, None, WIN]],
            'replies': [['c', -60, None, LOSS], ['d', -250, None, LOSS]]}
    assert holds(data)
    assert not holds({**data, 'played': [['b', 60, None, DRAW]]})
