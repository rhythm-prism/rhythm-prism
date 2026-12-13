from router.sonolus.index import sonolus

from sonolus_models import ServerItemDetails

from db.models import ReplayItem as ReplayItemDB
from db.session import create_session_context
from utils.exceptions import RPException
from utils.sonolus.replay import get_replay_stmt_base, to_replay_item


@sonolus.replay.detail(ServerItemDetails)
async def replay_detail(ctx, name: str):
    
    async with create_session_context() as session:
        
        stmt = get_replay_stmt_base()\
                .where(ReplayItemDB.id == name)\
                .where(ReplayItemDB.data_url.is_not(None))
        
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
