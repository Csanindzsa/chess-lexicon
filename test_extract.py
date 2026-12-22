from extract import band, candidates, pick, win

TAGS = {'WhiteElo': '900', 'BlackElo': '1300'}


def test_win_is_white_pov_and_handles_mate():
    assert win('0.0') == 50
    assert win('#3') == 100 and win('#-3') == 0
    assert win('1.0') + win('-1.0') == 100


def test_band():
    assert [band(r) for r in (399, 400, 1199, 1200, 3100)] == [0, 400, 800, 1200, 2800]


def test_black_mistake_and_final_mate_without_eval():
    text = ('1. e4 { [%eval 0.2] [%clk 0:05:00] } 1... e5 { [%eval 0.2] [%clk 0:05:00] } '
            '2. Qh5 { [%eval -0.3] [%clk 0:05:00] } 2... Nc6 { [%eval 0.0] [%clk 0:05:00] } '
            '3. Bc4 { [%eval 0.0] [%clk 0:05:00] } 3... Nf6?? { [%eval #1] [%clk 0:05:00] } '
            '4. Qxf7# { [%clk 0:05:00] } 1-0')
    got = [(uci, kind, rating) for _, uci, kind, _, rating, _ in candidates(TAGS, text)]
    assert ('g8f6', 'mistake', 1300) in got
    assert not any(uci == 'h5f7' and kind == 'mistake' for uci, kind, _ in got)


def test_tricky_needs_a_failed_reply_and_time_on_the_clock():
    text = '1. e4 {{ [%eval -0.3] [%clk 0:05:00] }} 1... f6 {{ [%eval 1.5] [%clk {}] }} 1-0'
    kinds = lambda clk: [k for *_, k, _, _, _ in candidates(TAGS, text.format(clk))]
    assert 'tricky' in kinds('0:05:00')
    assert 'tricky' not in kinds('0:00:10')


def test_pick_caps_and_separates():
    found = [('e%d' % p, 'a2a3', 'mistake', 20, 1500, p) for p in range(0, 60, 3)]
    got = pick(found, 'g')
    assert len(got) == 2 and abs(got[0][5] - got[1][5]) >= 8
