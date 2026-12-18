from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from const.chart import ChartPublishStatus
from const.user import UserPermission
from db.models import Chart as ChartDB, User as UserDB
from db.session import create_session
from schemas.responses import ChartRankingListResponse, ChartRankingRecordResponse
from utils.dependencies import get_current_user_id_optional
from utils.exceptions import RPException
from utils.leaderboard import get_chart_top_replays


router = APIRouter()


@router.get("/chart/ranking", response_model=ChartRankingListResponse)
async def get_chart_ranking(
    chart_id: str,
    limit: int = Query(10, ge=1, le=50),
    user_id: str | None = Depends(get_current_user_id_optional),
    session: AsyncSession = Depends(create_session),
):
    chart = await session.get(ChartDB, chart_id)
    if chart is None or chart.is_deleted:
        raise RPException.ChartNotFound()

    if chart.publish_status != ChartPublishStatus.PUBLIC:
        user = await session.get(UserDB, user_id) if user_id is not None else None
        if user is None or (
            chart.author_user_id != user_id
            and user.permission < UserPermission.MODERATOR
        ):
            raise RPException.ChartNotFound()

    records = await get_chart_top_replays(session, chart_id, limit)
    return ChartRankingListResponse(
        records=[
            ChartRankingRecordResponse(
                rank=rank,
                player=replay.author,
                score=replay.score,
                accuracyScore=replay.accuracy_score,
                createdAt=replay.created_at,
            )
            for rank, replay in records
        ]
    )
