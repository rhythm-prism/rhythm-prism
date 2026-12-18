from router.sonolus.index import sonolus

from sonolus_models import (
    ServerLevelResultInfo, 
    ServerForm, 
    SonolusIcon, 
    ServerSubmitLevelResultResponse,
    ServerOption
)
import io
import gzip
import json
import hashlib
import sqlalchemy as sql
from pydantic import BaseModel
from fastapi import status
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from const.chart import (
    MAX_REPLAY_COMPRESSED_FILE_SIZE,
    MAX_REPLAY_FILE_SIZE,
    MAX_REPLAY_CONFIGURATION_COMPRESSED_FILE_SIZE,
    MAX_REPLAY_CONFIGURATION_FILE_SIZE,
    GRADE_DISP,
    ChartPublishStatus,
)
from const.version import SonolusItemVersion
from const.user import UserPermission
from const.env import S3_HOST
from utils.exceptions import RPException
from utils.idutils import generate_replay_id, decode_sonolus_session_id
from utils.s3utils import upload_s3
from schemas.storage import UploadData
from db.session import create_session_context
from db.models import (
    User as UserDB,
    Chart as ChartDB,
    ReplayItem as ReplayItemDB
)



class ServerUploadLevelResultResponse(BaseModel):
    pass

@sonolus.level.result_info(ServerLevelResultInfo)
async def result_info(ctx):
    return ServerLevelResultInfo(
        submits=[
            ServerForm(
                type="submit",
                title="リプレイを送信",
                icon=SonolusIcon.Replay,
                description="リプレイを送信し、ランキングにスコアを掲載します。",
                help=None,
                requireConfirmation=False,
                options=[
                ]
            )
        ]
    )
    
@sonolus.level.result_submit(ServerSubmitLevelResultResponse)
async def result_submit(ctx, body):
    if ctx.user_session is None:
        raise RPException.RequiredSonolusLogin()
    
    user_id = decode_sonolus_session_id(ctx.user_session)
    replay = body.replay
    
    async with create_session_context() as session:

        user = await session.get(UserDB, user_id)
        
        if not user:
            raise RPException.UserNotFound()
        elif user.permission < UserPermission.NORMAL:
            raise RPException.UserBanned()
        
        chart = await session.get(ChartDB, replay.level.name)
        if (
            chart is None
            or chart.is_deleted
            or (
                chart.publish_status != ChartPublishStatus.PUBLIC
                and chart.author_user_id != user_id
            )
        ):
            raise RPException.ChartNotFound()

        replay_id = generate_replay_id()

        replay_item = ReplayItemDB(
            id=replay_id,
            version=SonolusItemVersion.REPLAY_ITEM,
            title=replay.title,
            subtitle=None,
            author=replay.author,
            author_user_id=user_id,
            description=replay.description,
            chart_id=replay.level.name,
            data_url=None,
            data_hash=replay.data.hash,
            configuration_url=None,
            configuration_hash=replay.configuration.hash,
        )
        
        session.add(replay_item)
            
        await session.commit()
    
    return ServerSubmitLevelResultResponse(
        key=replay_id,
        hashes=[replay.data.hash, replay.configuration.hash]
    )

@sonolus.level.result_upload(ServerUploadLevelResultResponse)
async def upload_result(ctx, upload_key: str, files: list[UploadFile]):
    """
    リプレイファイル/設定ファイルの投稿エンドポイント
    POST /sonolus/levels/result/upload
    """
    
    if ctx.user_session is None:
        raise RPException.RequiredSonolusLogin()
    
    user_id = decode_sonolus_session_id(ctx.user_session)

    # ファイルがあるかチェック（ないことはあり得ないはずだけど一応）
    if not files:
        return JSONResponse(
            content={"message": "ファイルが添付されていません。"},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    # リプレイファイルが大きすぎないかチェック
    replay_file = await files[0].read(MAX_REPLAY_COMPRESSED_FILE_SIZE + 1)
    if len(replay_file) > MAX_REPLAY_COMPRESSED_FILE_SIZE:
        return JSONResponse(
            content={"message": "リプレイファイルが大きすぎるためアップロードできません。"},
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
        )
    
    # 設定ファイルが大きすぎないかチェック
    configuration_file = await files[1].read(MAX_REPLAY_CONFIGURATION_COMPRESSED_FILE_SIZE + 1)
    if len(configuration_file) > MAX_REPLAY_CONFIGURATION_COMPRESSED_FILE_SIZE:
        return JSONResponse(
            content={"message": "設定ファイルが大きすぎるためアップロードできません。"},
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
        )

    # リプレイファイルの解凍後が大きすぎないかチェック
    with gzip.GzipFile(fileobj=io.BytesIO(replay_file)) as compressed:
        decompressed = compressed.read(MAX_REPLAY_FILE_SIZE + 1)
    if len(decompressed) > MAX_REPLAY_FILE_SIZE:
        return JSONResponse(
            content={"message": "リプレイファイルが大きすぎるためアップロードできません。"},
            status_code=status.HTTP_413_CONTENT_TOO_LARGE
        )

    # リプレイを読みこみ
    replay = json.loads(decompressed)
    
    # リザルトを取得し、保存
    result = replay["result"]

    grade: str = result["grade"]                    # allPerfect/fullCombo/pass/fail
    arcade_score: int = result["arcadeScore"]       # スコア
    accuracy_score: int = result["accuracyScore"]   # 精度スコア
    combo: int = result["combo"]
    perfect: int = result["perfect"]
    great: int = result["great"]
    good: int = result["good"]
    miss: int = result["miss"]
    total_count: int = result["totalCount"]
    
    async with create_session_context() as session:
        
        user = await session.get(UserDB, user_id)
        
        if not user:
            raise RPException.UserNotFound()
        elif user.permission < UserPermission.NORMAL:
            raise RPException.UserBanned()
        
        # keyからレコードを取得
        replay_item = await session.get(ReplayItemDB, upload_key)
        if not replay_item:
            return JSONResponse(
                content={"message": "リプレイ情報がサーバー上に登録されていないため、リプレイをアップロードできませんでした。"},
                status_code=status.HTTP_404_NOT_FOUND
            )

        if replay_item.author_user_id != user_id:
            raise RPException.NoPermission()
        chart = await session.get(ChartDB, replay_item.chart_id)
        if (
            chart is None
            or chart.is_deleted
            or (
                chart.publish_status != ChartPublishStatus.PUBLIC
                and chart.author_user_id != user_id
            )
        ):
            raise RPException.ChartNotFound()
        
        # ハッシュがsubmit時と変わっていないかチェック
        if (
            hashlib.sha1(replay_file).hexdigest() != replay_item.data_hash or
            hashlib.sha1(configuration_file).hexdigest() != replay_item.configuration_hash
        ):
            return JSONResponse(
                content={"message": "不正なリプレイファイルが送信されたため、リプレイをアップロードできませんでした。"},
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        data_key = "/".join([replay_item.chart_id, replay_item.id, replay_item.data_hash])
        data_url = "/".join([S3_HOST, data_key])
        configuration_key = "/".join([replay_item.chart_id, replay_item.id, replay_item.configuration_hash])
        configuration_url = "/".join([S3_HOST, configuration_key])
        
        replay_item.subtitle = f"{GRADE_DISP.get(grade, "")} {arcade_score} {accuracy_score} | {perfect} / {great} / {good} / {miss}"
        replay_item.grade = grade
        replay_item.score = arcade_score
        replay_item.accuracy_score = accuracy_score
        replay_item.combo = combo
        replay_item.perfect_count = perfect
        replay_item.great_count = great
        replay_item.good_count = good
        replay_item.miss_count = miss
        replay_item.data_url = data_url
        replay_item.configuration_url = configuration_url
        
        # リプレイをS3にアップロード
        await upload_s3([
            UploadData(data_key, replay_file),
            UploadData(configuration_key, configuration_file)
        ])
        
        await session.commit()
    
    return ServerUploadLevelResultResponse()