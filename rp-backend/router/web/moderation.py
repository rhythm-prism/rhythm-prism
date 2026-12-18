import json
import logging
import os

import httpx
import sqlalchemy as sql
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from const.chart import ChartPublishStatus, R18Status
from const.user import UserPermission
from db.models import Chart as ChartDB, ChartModerationCase, User as UserDB
from db.session import create_session, create_session_context
from schemas.responses import (
    ChartModerationCaseListResponse,
    ChartModerationCaseResponse,
)
from schemas.requests import ChartModerationCreateRequest
from utils.dependencies import get_current_user_id
from utils.exceptions import RPException
from utils.idutils import generate_auth_id
from utils.time import convert_timestamp_to_datetime, get_timestamp


logger = logging.getLogger(__name__)
router = APIRouter()

DISCORD_API_BASE = "https://discord.com/api/v10"
VIOLATION_CHANNEL_ID = "1583136111067136070"

ACTION_LABELS = {
    "warning": "厳重注意",
    "set_r18": "R18譜面に再設定",
    "private": "非公開",
    "delete": "削除",
}


def _case_response(case: ChartModerationCase) -> ChartModerationCaseResponse:
    return ChartModerationCaseResponse(
        id=case.id,
        chartId=case.chart_id,
        chartTitle=case.chart_title,
        offenderUserId=case.offender_user_id,
        offenderName=case.offender_name,
        operatorUserId=case.operator_user_id,
        operatorName=case.operator_name,
        articleClauses=json.loads(case.article_clauses),
        action=case.action,
        createdAt=case.created_at,
        dmStatus=case.dm_status,
        channelStatus=case.channel_status,
    )


def _safe_content(value: str) -> str:
    return (
        value.replace("@", "@\u200b")
        .replace("`", "\u02cb")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _dm_message(case: ChartModerationCase) -> str:
    clauses = "\n".join(
        f"・{_safe_content(clause)}"
        for clause in json.loads(case.article_clauses)
    )
    if case.action == "warning":
        treatment = "運営から厳重注意を行います。"
        follow_up = "該当箇所を確認し、今後同様の規約違反がないようご対応ください。"
    elif case.action == "set_r18":
        treatment = "譜面をR18に再設定しました。"
        follow_up = "再公開する場合は、譜面の内容に合わせてR18設定を維持してください。"
    elif case.action == "private":
        treatment = "譜面を非公開にしました。"
        follow_up = "再度公開する場合は、違反箇所を修正したうえで投稿してください。"
    else:
        treatment = "譜面を削除しました。"
        follow_up = "ご不明な点がある場合は運営までお問い合わせください。"

    return (
        "【お知らせと厳重注意】\n"
        f"譜面「{_safe_content(case.chart_title)}」において規約違反が確認されたため、"
        f"{treatment}\n\n"
        "違反した規約\n"
        f"{clauses}\n\n"
        f"{follow_up}"
    )


def _channel_message(case: ChartModerationCase) -> str:
    clauses = "、".join(json.loads(case.article_clauses))
    return (
        "【違反譜面の対処ログ】\n"
        f"違反者: {_safe_content(case.offender_name)} ({case.offender_user_id})\n"
        f"譜面ID: {case.chart_id}\n"
        f"違反条項: {clauses}\n"
        f"対処方法: {ACTION_LABELS[case.action]}\n"
        f"対処者: {_safe_content(case.operator_name)} ({case.operator_user_id})\n"
        f"対処日時: {convert_timestamp_to_datetime(case.created_at).isoformat()}\n"
        f"履歴ID: {case.id}"
    )


async def _discord_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    token: str,
    *,
    json_body: dict,
) -> httpx.Response:
    response = await client.request(
        method,
        url,
        headers={"Authorization": f"Bot {token}"},
        json=json_body,
    )
    response.raise_for_status()
    return response


async def send_moderation_notifications(case_id: str) -> None:
    async with create_session_context() as session:
        case = await session.get(ChartModerationCase, case_id)
        if case is None:
            logger.error("Moderation case disappeared before notification: %s", case_id)
            return
        offender = await session.get(UserDB, case.offender_user_id)
        discord_id = offender.discord_id if offender is not None else None
        dm_message = _dm_message(case)
        channel_message = _channel_message(case)
        dm_status = case.dm_status
        channel_status = case.channel_status
        dm_error = case.dm_error
        channel_error = case.channel_error

    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        dm_status = "failed" if dm_status != "sent" else dm_status
        channel_status = "failed" if channel_status != "sent" else channel_status
        dm_error = "DISCORD_BOT_TOKEN is not configured" if dm_status == "failed" else dm_error
        channel_error = (
            "DISCORD_BOT_TOKEN is not configured"
            if channel_status == "failed"
            else channel_error
        )
    else:
        async with httpx.AsyncClient(
            base_url=DISCORD_API_BASE,
            timeout=httpx.Timeout(10.0),
        ) as client:
            if dm_status != "sent":
                try:
                    if not discord_id:
                        raise ValueError("Discord account is not linked")
                    dm_channel = await _discord_request(
                        client,
                        "POST",
                        "/users/@me/channels",
                        token,
                        json_body={"recipient_id": str(discord_id)},
                    )
                    dm_channel_id = dm_channel.json().get("id")
                    if not dm_channel_id:
                        raise ValueError("Discord did not return a DM channel")
                    await _discord_request(
                        client,
                        "POST",
                        f"/channels/{dm_channel_id}/messages",
                        token,
                        json_body={
                            "content": dm_message,
                            "allowed_mentions": {"parse": []},
                        },
                    )
                    dm_status = "sent"
                    dm_error = None
                except (httpx.HTTPError, ValueError) as error:
                    logger.warning("Could not send moderation DM for %s", case_id, exc_info=True)
                    dm_status = "failed"
                    dm_error = str(error)[:500]

            if channel_status != "sent":
                try:
                    await _discord_request(
                        client,
                        "POST",
                        f"/channels/{VIOLATION_CHANNEL_ID}/messages",
                        token,
                        json_body={
                            "content": channel_message,
                            "allowed_mentions": {"parse": []},
                        },
                    )
                    channel_status = "sent"
                    channel_error = None
                except httpx.HTTPError as error:
                    logger.warning(
                        "Could not send moderation channel log for %s",
                        case_id,
                        exc_info=True,
                    )
                    channel_status = "failed"
                    channel_error = str(error)[:500]

    async with create_session_context() as session:
        case = await session.get(ChartModerationCase, case_id)
        if case is None:
            return
        case.dm_status = dm_status
        case.channel_status = channel_status
        case.dm_error = dm_error
        case.channel_error = channel_error
        await session.commit()


@router.get(
    "/moderation/chart-cases",
    response_model=ChartModerationCaseListResponse,
)
async def get_chart_moderation_cases(
    chart_id: str | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(create_session),
):
    user = await session.get(UserDB, user_id)
    if user is None:
        raise RPException.UserNotFound()
    if user.permission < UserPermission.MODERATOR:
        raise RPException.NoPermission()

    stmt = sql.select(ChartModerationCase).order_by(
        ChartModerationCase.created_at.desc(),
        ChartModerationCase.id.desc(),
    )
    if chart_id:
        stmt = stmt.where(ChartModerationCase.chart_id == chart_id)
    cases = (await session.execute(stmt.offset(offset).limit(limit + 1))).scalars().all()
    has_next = len(cases) > limit
    cases = cases[:limit]
    stale_before = get_timestamp() - 120
    recovered_stale_notification = False
    for case in cases:
        if case.created_at > stale_before:
            continue
        if case.dm_status == "pending":
            case.dm_status = "failed"
            case.dm_error = "Notification task did not finish"
            recovered_stale_notification = True
        if case.channel_status == "pending":
            case.channel_status = "failed"
            case.channel_error = "Notification task did not finish"
            recovered_stale_notification = True
    if recovered_stale_notification:
        await session.commit()

    return ChartModerationCaseListResponse(
        cases=[_case_response(case) for case in cases],
        nextOffset=offset + limit if has_next else None,
    )


@router.post(
    "/moderation/chart-cases",
    response_model=ChartModerationCaseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_chart_moderation_case(
    body: ChartModerationCreateRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(create_session),
):
    user = await session.get(UserDB, user_id)
    if user is None:
        raise RPException.UserNotFound()
    if user.permission < UserPermission.MODERATOR:
        raise RPException.NoPermission()
    if body.action == "delete" and user.permission < UserPermission.ADMINISTRATOR:
        raise RPException.NoPermission()

    chart = await session.get(ChartDB, body.chart_id)
    if chart is None or chart.is_deleted:
        raise RPException.ChartNotFound()
    offender = await session.get(UserDB, chart.author_user_id)
    if offender is None:
        raise RPException.UserNotFound()

    match body.action:
        case "warning":
            offender.warning_count = (offender.warning_count or 0) + 1
        case "set_r18":
            chart.r18 = R18Status.R18
        case "private":
            chart.publish_status = ChartPublishStatus.PRIVATE
        case "delete":
            chart.is_deleted = True

    moderation_case = ChartModerationCase(
        id=generate_auth_id(),
        chart_id=chart.id,
        chart_title=chart.title,
        offender_user_id=offender.id,
        offender_name=offender.name,
        operator_user_id=user.id,
        operator_name=user.name,
        article_clauses=json.dumps(body.article_clauses, ensure_ascii=False),
        action=body.action,
        dm_status="pending",
        channel_status="pending",
        created_at=get_timestamp(),
    )
    session.add(moderation_case)
    await session.commit()
    await session.refresh(moderation_case)
    background_tasks.add_task(send_moderation_notifications, moderation_case.id)
    return _case_response(moderation_case)


@router.post(
    "/moderation/chart-cases/{case_id}/retry",
    response_model=ChartModerationCaseResponse,
)
async def retry_chart_moderation_notifications(
    case_id: str,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
    session: AsyncSession = Depends(create_session),
):
    user = await session.get(UserDB, user_id)
    if user is None:
        raise RPException.UserNotFound()
    if user.permission < UserPermission.MODERATOR:
        raise RPException.NoPermission()

    stmt = (
        sql.select(ChartModerationCase)
        .where(ChartModerationCase.id == case_id)
        .with_for_update()
    )
    moderation_case = (await session.execute(stmt)).scalar_one_or_none()
    if moderation_case is None:
        raise HTTPException(status_code=404, detail="対処履歴が見つかりません")
    if (
        moderation_case.dm_status == "sent"
        and moderation_case.channel_status == "sent"
    ):
        raise HTTPException(status_code=409, detail="通知はすでに送信済みです")
    if (
        moderation_case.dm_status != "failed"
        and moderation_case.channel_status != "failed"
    ):
        raise HTTPException(status_code=409, detail="再送が必要な通知はありません")

    if moderation_case.dm_status != "sent":
        moderation_case.dm_status = "pending"
        moderation_case.dm_error = None
    if moderation_case.channel_status != "sent":
        moderation_case.channel_status = "pending"
        moderation_case.channel_error = None
    await session.commit()
    await session.refresh(moderation_case)
    background_tasks.add_task(send_moderation_notifications, moderation_case.id)
    return _case_response(moderation_case)
