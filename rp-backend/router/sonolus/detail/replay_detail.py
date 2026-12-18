from router.sonolus.index import sonolus

from sonolus_models import ServerItemDetails

from db.models import ReplayItem as ReplayItemDB
from db.models import Chart as ChartDB
from db.session import create_session_context
from utils.exceptions import RPException
from utils.sonolus.replay import get_replay_stmt_base, to_replay_item
from const.chart import ChartPublishStatus
from utils.idutils import decode_sonolus_session_id
import sqlalchemy as sql


@sonolus.replay.detail(ServerItemDetails)
async def replay_detail(ctx, name: str):
    user_id = (
        decode_sonolus_session_id(ctx.user_session)
        if ctx.user_session is not None
        else None
    )
    
    async with create_session_context() as session:
        
        stmt = get_replay_stmt_base()\
                .where(ReplayItemDB.id == name)\
                .where(ReplayItemDB.data_url.is_not(None))\
                .where(
                    ReplayItemDB.chart.has(
                        sql.and_(
                            ChartDB.is_deleted.is_(False),
                            sql.or_(
                                ChartDB.publish_status == ChartPublishStatus.PUBLIC,
                                ChartDB.author_user_id == user_id,
                            ),
                        )
                    )
                )
        
        replay = (await session.execute(stmt)).scalar()
        if replay is None:
            raise RPException.ReplayNotFound()

        replay_item = to_replay_item(replay)

    return ServerItemDetails(
        item=replay_item,
        description=replay_item.description,
        actions=[],
        hasCommunity=False,
        leaderboards=[],
        sections=[],
    )
