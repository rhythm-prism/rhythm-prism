from db.models import Chart as ChartDB
from const.chart import ChartPublishStatus
from utils.exceptions import RPException


async def require_chart_access(session, chart_id: str, user_id: str | None = None) -> ChartDB:
    chart = await session.get(ChartDB, chart_id)
    if (
        chart is None
        or chart.is_deleted
        or (
            chart.publish_status != ChartPublishStatus.PUBLIC
            and chart.author_user_id != user_id
        )
    ):
        raise RPException.ChartNotFound()
    return chart
