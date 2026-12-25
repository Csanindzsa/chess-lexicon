# ChessLexicon

An Anki deck of chess positions from real games. Look at the board, decide on a move, say it in chess
notation (`Nf3`, `exd5`, `O-O`), then turn the card. The back shows the best move and the board after it.

## Install
1. Get the complete deck on [AnkiWeb](https://ankiweb.net/shared/info/1279544516), or download only the file for your level
   from the [latest release](https://github.com/Csanindzsa/chess-lexicon/releases/latest) (levels are Lichess ratings).
2. Open it with Anki on a computer, phone or tablet. It works offline.
3. Each level has two subdecks, **White to move** and **Black to move**. Study one, or tap the level for both.

**Studying both colours?** By default Anki shows one colour first. In the deck options, under
*Display Order*, set *New card gather order* to **Random notes**.

Most people only need the file for their level. AnkiWeb limits the size of your whole synced collection.

## Grading
- **Again**: wrong move, or you could not name it in notation
- **Hard**: right, but slow or unsure
- **Good**: right
- **Easy**: right and immediate

Any move listed under "Also accepted" counts as right.

## Tricky moves
These are deliberately *not* the best move. Each is a sacrifice, a fork or a mate threat that sets the opponent a problem that has only one good answer.
The back also shows that answer and the best move, so you know what you risk.

## How the answers were chosen
- Positions come from rated Lichess games, mostly moments where a player of that level went wrong.
- Stockfish 19 searched each position twice (300 thousand, then 2 million nodes). Both had to agree.
- A random check of 400 main cards with 20 million nodes still accepted the main answer on all 400.
  On 35, a borderline alternative would have been judged differently.
- Tricky moves were checked again with 10 million nodes, and dropped if they changed the likely result.
- Accepted moves are within 5% winning chance of the best move. Every other move is at least 10% worse.
- Positions without such a clear answer were left out. A finite search can still be wrong.
- The 0-400 level holds simpler positions from 400-800 games, because Lichess ratings start at 400.

## Rebuild
    uv sync
    uv run python extract.py games.pgn.zst data/cand/games.db   # find candidate positions
    uv run python analyse.py                                     # Stockfish, can be stopped and restarted
    uv run python recheck_tricky.py                              # deeper check of tricky moves
    uv run python export.py                                      # writes dist/*.apkg
    uv run pytest

Stockfish 19 is expected at `bin/stockfish/stockfish-linux-x86-64-universal`.

## Credits
Games: [Lichess open database](https://database.lichess.org) (CC0). Engine: [Stockfish](https://stockfishchess.org).
Piece images: Colin M.L. Burnett, licensed under GFDL, BSD and GPL.

## License
Code: [GPL-3.0-or-later](LICENSE). The piece images keep their own licenses, see Credits.
