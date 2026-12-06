import chess
import chess.engine
import threading
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Roblox Stockfish AI")

engine = None
engine_lock = threading.Lock()


class AnalysisRequest(BaseModel):
    fen: str = Field(min_length=10, max_length=120)
    depth: int = Field(default=12, ge=1, le=18)


@app.on_event("startup")
def startup():
    global engine

    engine = chess.engine.SimpleEngine.popen_uci(
        "/usr/games/stockfish"
    )

    engine.configure({
        "Threads": 1,
        "Hash": 64
    })


@app.on_event("shutdown")
def shutdown():
    global engine

    if engine:
        engine.quit()


@app.get("/")
def home():
    return {
        "status": "online",
        "engine": "Stockfish",
        "version": "1.0"
    }


@app.post("/analyze")
def analyze(data: AnalysisRequest):

    if engine is None:
        raise HTTPException(503, "Engine unavailable")

    try:
        board = chess.Board(data.fen)

        if not board.is_valid():
            raise ValueError("Invalid chess position")

        if board.is_game_over():
            raise ValueError("Game already finished")

        with engine_lock:

            info = engine.analyse(
                board,
                chess.engine.Limit(depth=data.depth)
            )

        pv = info.get("pv", [])

        if not pv:
            raise ValueError("No move found")

        best_move = pv[0]
        score = info["score"].pov(board.turn)

        if score.is_mate():
            evaluation = "M" + str(score.mate())
        else:
            evaluation = round(score.score() / 100, 2)

        temp_board = board.copy()
        pv_san = []

        for move in pv:
            pv_san.append(temp_board.san(move))
            temp_board.push(move)

        return {
            "best_move": best_move.uci(),
            "best_san": board.san(best_move),
            "evaluation": evaluation,
            "depth": info.get("depth", data.depth),
            "pv": pv_san
        }

    except (ValueError, chess.InvalidMoveError) as error:
        raise HTTPException(422, str(error))
