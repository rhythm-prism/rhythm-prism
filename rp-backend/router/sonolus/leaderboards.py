from router.sonolus.index import sonolus

from sonolus_fastapi.utils.context import SonolusContext
from sonolus_models import (
    ServerItemLeaderboardDetails,
    ServerItemLeaderboardRecord,
    ServerItemLeaderboardRecordDetails,
    ReplayItem
)
import sqlalchemy as sql
from sqlalchemy.orm import aliased, selectinload

from db.session import create_session_context
from db.models import (
    ReplayItem as ReplayItemDB
)
from utils.exceptions import RPException
from utils.sonolus.replay import to_replay_item, get_replay_stmt_base



@sonolus.level.leaderboard.detail(ServerItemLeaderboardDetails)
async def leaderboard_detail(ctx: SonolusContext, item_name: str, leaderboard_name: str):
    
    top_records = []
    
    async with create_session_context() as session:
    
        rank_stmt = sql.select(
            ReplayItemDB,
            sql.func.row_number().over(
                partition_by=ReplayItemDB.author_user_id,
                order_by=(ReplayItemDB.accuracy_score.desc(), ReplayItemDB.created_at.asc())
            ).label("row_num")
        )\
        .where(ReplayItemDB.chart_id == item_name)\
        .subquery()
        
        best_stmt = aliased(ReplayItemDB, rank_stmt)
        
        stmt = sql.select(best_stmt)\
                  .where(rank_stmt.c.row_num == 1)\
                  .order_by(best_stmt.accuracy_score.desc(), best_stmt.created_at.asc())\
                  .limit(5)
        
        top_replay = (await session.execute(stmt)).scalars().all()
        
        rank = 1
        prev_val = None
        for pos, replay in enumerate(top_replay, 1):
            
            if prev_val != replay.score:
                rank = pos
            
            top_records.append(
                ServerItemLeaderboardRecord(
                    name=replay.id,
                    rank=f"#{rank}",
                    player=replay.author,
                    playerUser=None,
                    value=replay.subtitle
                )
            )
            
            prev_val = replay.score
        

    return ServerItemLeaderboardDetails(
        topRecords=top_records
    )

@sonolus.level.leaderboard.record_detail(ServerItemLeaderboardRecordDetails)
async def leaderboard_record_detail(ctx: SonolusContext, item_name: str, leaderboard_name: str, record_name: str):
    
    async with create_session_context() as session:
        
        stmt = get_replay_stmt_base()\
                .where(ReplayItemDB.id == record_name)
        
        replay = (await session.execute(stmt)).scalar()
        
        if not replay:
            raise RPException.ReplayNotFound()
        
        replay_item = to_replay_item(replay)
        
    return ServerItemLeaderboardRecordDetails(
        replays=[replay_item]
    )