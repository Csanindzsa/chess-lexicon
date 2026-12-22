# ChessLexicon plan (22 Dec 2026)

Public Anki deck, about 100,000 positions, for all levels.

## Decisions
- Source: Lichess rated games (CC0), streamed. All answers come from one pinned Stockfish 19 with fixed node counts.
  Lichess %eval is only used to find candidates, never as an answer. No Lc0, Maia, cached eval DB or DuckDB.
- Colours 50/50. No personal games; the deck is for everyone.
- About 80% positions where a player went wrong, 20% where they played well.
- No opening names on cards or in deck names.

## Decks (Lichess rating of the player who faced the position; starting targets)
0-400: 5,000 | 400-800: 12,000 | 800-1200: 20,000 | 1200-1600: 22,000 | 1600-2000: 20,000 |
2000-2400: 13,000 | 2400-2800: 7,000 | 2800+: up to 1,000 | Tricky moves: up to 5,000 extra, as many as pass, own deck split by band.
Lichess has no ratings below 400, so 0-400 is built from the simplest 400-800 positions
(mate in 1-2, hanging pieces, simple recaptures).

Every band, including inside Tricky moves, has two subdecks by side to move, split about 50/50:
`ChessLexicon::0800-1200::White to move`, `ChessLexicon::0800-1200::Black to move`,
`ChessLexicon::Tricky moves::0800-1200::Black to move`. Zero-padded names keep the bands in order.
Studying a band includes both colours; check in stage 2 that new cards from the two subdecks are mixed.

## Accepted answers
- Within 5 percentage points of win probability of the best move (about half a pawn of Stockfish evaluation in an equal position).
  The hard maximum is 10 (about 1.1 pawns).
- This is engine evaluation, not material: a sound pawn sacrifice already scores well and is accepted.
- Same outcome class as the best move: a move that turns a win into a draw/loss, or a draw into a loss, is never accepted.
- At most 3 answers. Every other move must be at least 10 percentage points worse, otherwise drop the card.
- Survivors get a much deeper second search. If the accepted set changes, drop the card.
- Store raw evaluations of the top 4 moves, so the tolerance can change without running Stockfish again.
- Compare tolerances of 3, 5 and 10 on the first 100 cards: cards kept, and answers per card.

## Tricky moves
Separate deck, because the answer is deliberately not the best move. Own criteria, modelled on Chess.com's published definition:
- a sacrifice, a fork, or a threat of forced mate (merely attacking one piece is not enough), not a retreat or simple recapture; costs more than the accepted tolerance but at most 10 percentage points of win probability; the best move is a different idea
- never changes the outcome class
- only one reply holds, and a real opponent with time on the clock missed it
- front: "Find the tricky move". Back: resulting board, plus one line with the correct reply and the best move.

## Stages
0. Done: project, dependencies, Stockfish 19 downloaded (checksum verified, never run), extract.py + tests, sample extracted.
1. Benchmark Stockfish; analyse.py (resumable, 12 workers, MultiPV 4); template + export.py; 100 cards
   covering every band, tricky moves, castling both ways, en passant, promotion, mate, disambiguation.
2. Re-import test in a throwaway Anki profile. Check iPhone/iPad by hand.
3. 5,000-card preview across all bands. Tune thresholds.
4. Full 100,000 in resumable batches. One .apkg per band plus a complete one.
5. Publish: check AnkiWeb size limits and piece-set licence first.

2% of games are held out of the deck (heldout=1) to test whether studying transfers to unseen positions.

## Git and backup
- Commit each working step after its tests pass, and push straight away.
- Code, tests, docs and thresholds are tracked. Stockfish and downloaded games are not: they can be fetched again.
- Stockfish results cannot be cheaply recreated: at the end of each batch, upload a compressed copy and the .apkg to a GitHub release.
