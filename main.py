
import chess
import chess.engine
import threading
import os
import secrets

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

app = FastAPI(title="Roblox Stockfish AI")

engine = None
engine_lock = threading.Lock()
API_KEY = os.environ.get("API_KEY", "")


class AnalysisRequest(BaseModel):
    fen: str = Field(min_length=10, max_length=120)
    depth: int = Field(default=12, ge=1, le=18)


def authenticate(key):
    if not API_KEY or not key or not secrets.compare_digest(key, API_KEY):
        raise HTTPException(401, "Invalid API key")


@app.on_event("startup")
def startup():
    global engine
    engine = chess.engine.SimpleEngine.popen_uci(
        "/usr/games/stockfish"
    )
    engine.configure({"Threads": 1, "Hash": 64})


@app.on_event("shutdown")
def shutdown():
    global engine
    if engine:
        engine.quit()


@app.get("/")
def home():
    return {"status": "online", "engine": "Stockfish"}


@app.post("/analyze")
def analyze(data: AnalysisRequest, x_api_key: str = Header(default="")):
    authenticate(x_api_key)

    if engine is None:
        raise HTTPException(503, "Engine unavailable")

    try:
        board = chess.Board(data.fen)

        if not board.is_valid() or board.is_game_over():
            raise ValueError("Invalid or finished position")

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

        evaluation = (
            "M" + str(score.mate())
            if score.is_mate()
            else round(score.score() / 100, 2)
        )

        temp = board.copy()
        pv_san = []

        for move in pv:
            pv_san.append(temp.san(move))
            temp.push(move)

        return {
            "best_move": best_move.uci(),
            "best_san": board.san(best_move),
            "evaluation": evaluation,
            "depth": info.get("depth", data.depth),
            "pv": pv_san
        }

    except (ValueError, chess.InvalidMoveError) as error:
        raise HTTPException(422, str(error))
