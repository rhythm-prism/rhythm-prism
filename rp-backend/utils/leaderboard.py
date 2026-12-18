import sqlalchemy as sql

from db.models import ReplayItem as ReplayItemDB


async def get_chart_top_replays(session, chart_id: str, limit: int):
    ranked_stmt = (
        sql.select(
            ReplayItemDB.id.label("id"),
            ReplayItemDB.author.label("author"),
            ReplayItemDB.subtitle.label("subtitle"),
            ReplayItemDB.score.label("score"),
            ReplayItemDB.accuracy_score.label("accuracy_score"),
            ReplayItemDB.created_at.label("created_at"),
            sql.func.row_number()
            .over(
                partition_by=ReplayItemDB.author_user_id,
                order_by=(
                    ReplayItemDB.accuracy_score.desc(),
                    ReplayItemDB.created_at.asc(),
                    ReplayItemDB.id.asc(),
                ),
            )
            .label("row_num"),
        )
        .where(
            ReplayItemDB.chart_id == chart_id,
            ReplayItemDB.accuracy_score.is_not(None),
            ReplayItemDB.score.is_not(None),
            ReplayItemDB.data_url.is_not(None),
        )
        .subquery()
    )
    stmt = (
        sql.select(
            ranked_stmt.c.id,
            ranked_stmt.c.author,
            ranked_stmt.c.subtitle,
            ranked_stmt.c.score,
            ranked_stmt.c.accuracy_score,
            ranked_stmt.c.created_at,
        )
        .where(ranked_stmt.c.row_num == 1)
        .order_by(
            ranked_stmt.c.accuracy_score.desc(),
            ranked_stmt.c.created_at.asc(),
            ranked_stmt.c.id.asc(),
        )
        .limit(limit)
    )
    replays = (await session.execute(stmt)).all()

    ranked_replays = []
    rank = 0
    previous_score = None
    for position, replay in enumerate(replays, 1):
        if replay.accuracy_score != previous_score:
            rank = position
        ranked_replays.append((rank, replay))
        previous_score = replay.accuracy_score

    return ranked_replays
