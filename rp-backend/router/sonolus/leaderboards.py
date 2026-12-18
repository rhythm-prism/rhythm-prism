from router.sonolus.index import sonolus

from sonolus_fastapi.utils.context import SonolusContext
from sonolus_models import (
    ServerItemLeaderboardDetails,
    ServerItemLeaderboardRecord,
    ServerItemLeaderboardRecordDetails,
    ReplayItem
)
import sqlalchemy as sql

from db.session import create_session_context
from db.models import (
    ReplayItem as ReplayItemDB,
    Chart as ChartDB,
)
from utils.exceptions import RPException
from utils.sonolus.replay import to_replay_item, get_replay_stmt_base
from const.chart import ChartPublishStatus
from utils.leaderboard import get_chart_top_replays



@sonolus.level.leaderboard.detail(ServerItemLeaderboardDetails)
async def leaderboard_detail(ctx: SonolusContext, item_name: str, leaderboard_name: str):
    
    top_records = []
    
    async with create_session_context() as session:
        chart = await session.get(ChartDB, item_name)
        if (
            chart is None
            or chart.is_deleted
            or chart.publish_status != ChartPublishStatus.PUBLIC
        ):
            raise RPException.ChartNotFound()

        top_replay = await get_chart_top_replays(session, item_name, 5)
        for rank, replay in top_replay:
            top_records.append(
                ServerItemLeaderboardRecord(
                    name=replay.id,
                    rank=f"#{rank}",
                    player=replay.author,
                    playerUser=None,
                    value=replay.subtitle
                )
            )

    return ServerItemLeaderboardDetails(
        topRecords=top_records
    )

@sonolus.level.leaderboard.record_detail(ServerItemLeaderboardRecordDetails)
async def leaderboard_record_detail(ctx: SonolusContext, item_name: str, leaderboard_name: str, record_name: str):
    
    async with create_session_context() as session:
        
        stmt = get_replay_stmt_base()\
                .where(
                    ReplayItemDB.id == record_name,
                    ReplayItemDB.chart.has(
                        sql.and_(
                            ChartDB.is_deleted.is_(False),
                            ChartDB.publish_status == ChartPublishStatus.PUBLIC,
                        )
                    ),
                )
        
        replay = (await session.execute(stmt)).scalar()
        
        if not replay:
            raise RPException.ReplayNotFound()
        
        replay_item = to_replay_item(replay)
        
    return ServerItemLeaderboardRecordDetails(
        replays=[replay_item]
    )