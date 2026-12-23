from fastapi import APIRouter, HTTPException

from club import catalog, database

router = APIRouter()


@router.get("")
def list_games(players: int = 2):
    rows = database.query("SELECT id, title FROM games WHERE players >= ?", players)
    return [{"id": game_id, "title": title} for game_id, title in rows]


@router.get("/{game_id}")
def show_game(game_id: int):
    rows = database.query("SELECT title FROM games WHERE id = ?", game_id)
    if not rows:
        raise HTTPException(404)
    return {"title": rows[0][0], "rating": catalog.rating(rows[0][0])}
