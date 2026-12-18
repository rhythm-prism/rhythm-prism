import sqlalchemy as sql
from sqlalchemy.orm import aliased

from db.models import ReplayItem as ReplayItemDB


async def get_chart_top_replays(session, chart_id: str, limit: int):
    ranked_stmt = (
        sql.select(
            ReplayItemDB,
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
    best_replay = aliased(ReplayItemDB, ranked_stmt)
    stmt = (
        sql.select(best_replay)
        .where(ranked_stmt.c.row_num == 1)
        .order_by(
            best_replay.accuracy_score.desc(),
            best_replay.created_at.asc(),
            best_replay.id.asc(),
        )
        .limit(limit)
    )
    replays = (await session.execute(stmt)).scalars().all()

    ranked_replays = []
    rank = 0
    previous_score = None
    for position, replay in enumerate(replays, 1):
        if replay.accuracy_score != previous_score:
            rank = position
        ranked_replays.append((rank, replay))
        previous_score = replay.accuracy_score

    return ranked_replays
