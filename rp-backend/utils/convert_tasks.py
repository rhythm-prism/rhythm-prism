import io
import asyncio
import hashlib
from compression import zstd
from utils import converter
from sqlalchemy.orm import joinedload

from const.env import (
    S3_HOST,
    SERVICE_PREFIX
)
from celery_app import celery_app
from schemas.storage import UploadData
from utils.s3utils import upload_s3, delete_s3
from utils.idutils import generate_background_id
from db.models import (
    BackgroundItem as BackgroundItemDB,
    Chart as ChartDB,
    PostItem as PostItemDB
)
from db.session import SessionMakerSync
from assets import sonolus_item_resource
from utils.redis import redis_client_sync
from const.version import SonolusItemVersion
from const.chart import ChartConversionStatus
from const.redis import (
    LOCK_CONVERT_JACKET_KEY,
    LOCK_CONVERT_JACKET_TIMEOUT,
    LOCK_CONVERT_BGM_KEY,
    LOCK_CONVERT_BGM_TIMEOUT,
    LOCK_CONVERT_CHART_KEY,
    LOCK_CONVERT_CHART_TIMEOUT
)



@celery_app.task(bind=True, queue="jacket", max_retries=None)
def upload_jacket(self, chart_id: str, jacket: bytes):
    
    # 同じ譜面に対して変換タスクが同時に投げられた場合、1つずつ処理する
    lock = redis_client_sync.lock(
        LOCK_CONVERT_JACKET_KEY.format(chart_id),
        timeout=LOCK_CONVERT_JACKET_TIMEOUT
    )
    
    if not lock.acquire(blocking=False):
        raise self.retry(countdown=3)
    
    try:
        delete_list = []
        upload_list = []

        # 変換
        converted_jacket, background = converter.convert_jacket(jacket)
        
        # hashを計算する
        original_jacket_hash =  hashlib.sha1(jacket).hexdigest()
        converted_jacket_hash = hashlib.sha1(converted_jacket.getvalue()).hexdigest()
        background_hash =       hashlib.sha1(background.getvalue()).hexdigest()
        
        # key
        converted_jacket_key = "/".join([chart_id, converted_jacket_hash])
        background_key =       "/".join([chart_id, background_hash])
        
        # 各ファイルのURL
        converted_jacket_url = "/".join([S3_HOST, converted_jacket_key])
        background_url =       "/".join([S3_HOST, background_key])
        
        with SessionMakerSync() as session:
            
            chart = session.get(ChartDB, chart_id)
            
            is_same_jacket = chart.jacket_hash == converted_jacket_hash
            is_same_background = chart.background_item.image_hash == background_hash if chart.background_item else False
            
            # ファイルの変更がない場合、変換完了とし、何も行わない
            if is_same_jacket and is_same_background:
                session.refresh(chart, with_for_update=True)
                chart.original_jacket_hash = original_jacket_hash
                chart.conversion_status |= ChartConversionStatus.JACKET_COMPLETE
                session.commit()
                return
            
            # 変換したファイルをアップロード対象にする
            if not is_same_jacket:
                upload_list.append(UploadData(converted_jacket_key, converted_jacket.getvalue()))
                
                if chart.jacket_hash:
                    delete_list.append("/".join([chart_id, chart.jacket_hash]))
            
            if not is_same_background:
                upload_list.append(UploadData(background_key, background.getvalue()))
                
                if chart.background_item:
                    delete_list.append("/".join([chart_id, chart.background_item.image_hash]))

            # ファイルをアップロードする
            asyncio.run(upload_s3(upload_list))
            
            # レコードの更新前に、最新の情報に更新しレコードにロックをかける
            session.refresh(chart, with_for_update=True)
            
            # 背景がないときには、新しくレコードを作る
            if not chart.background_item:
                background_item_id = "-".join([SERVICE_PREFIX, generate_background_id()])
                background_item = BackgroundItemDB(
                    id = background_item_id,
                    version = SonolusItemVersion.BACKGROUND_ITEM,
                    title = chart.title,
                    subtitle = chart.composer,
                    author = "RhythmPrism",
                    thumbnail_url = converted_jacket_url,
                    thumbnail_hash = converted_jacket_hash,
                    data_url = sonolus_item_resource.BACKGROUND_DATA_URL,
                    data_hash = sonolus_item_resource.BACKGROUND_DATA_HASH,
                    image_url = background_url,
                    image_hash = background_hash,
                    configuration_url = sonolus_item_resource.BACKGROUND_CONFIG_URL,
                    configuration_hash = sonolus_item_resource.BACKGROUND_CONFIG_HASH
                )
                session.add(background_item)
                
                chart.background_item_id = background_item_id
            
            else:
                session.refresh(chart.background_item, with_for_update=True)
                
                if not is_same_background:
                    chart.background_item.version = SonolusItemVersion.BACKGROUND_ITEM
                    chart.background_item.image_url = background_url
                    chart.background_item.image_hash = background_hash
                
                if not is_same_jacket:
                    chart.background_item.thumbnail_url = converted_jacket_url
                    chart.background_item.thumbnail_hash = converted_jacket_hash
            
            if not is_same_jacket:
                chart.jacket_hash = converted_jacket_hash
                chart.jacket_url = converted_jacket_url
            
            chart.original_jacket_hash = original_jacket_hash
            chart.conversion_status |= ChartConversionStatus.JACKET_COMPLETE
        
            session.commit()
            
        if len(delete_list) != 0:
            asyncio.run(delete_s3(delete_list))
    
    finally:
        lock.release()
            

@celery_app.task(bind=True, queue="bgm", max_retries=None)
def upload_bgm(self, chart_id: str, bgm: bytes, start_time: float = 15.0):
    
    # 同じ譜面に対して変換タスクが同時に投げられた場合、1つずつ処理する
    lock = redis_client_sync.lock(
        LOCK_CONVERT_BGM_KEY.format(chart_id),
        timeout=LOCK_CONVERT_BGM_TIMEOUT
    )
    
    if not lock.acquire(blocking=False):
        raise self.retry(countdown=3)
    
    try:
        delete_list = []
        upload_list = []
        
        # 変換
        converted_bgm, preview = converter.convert_bgm(bgm, start_time)

        # hashを計算する
        original_bgm_hash = hashlib.sha1(bgm).hexdigest()
        converted_bgm_hash = hashlib.sha1(converted_bgm.getvalue()).hexdigest()
        preview_hash =       hashlib.sha1(preview.getvalue()).hexdigest()
        
        # key
        converted_bgm_key = "/".join([chart_id, converted_bgm_hash])
        preview_key =       "/".join([chart_id, preview_hash])
        
        # 各ファイルのURL
        converted_bgm_url = "/".join([S3_HOST, converted_bgm_key])
        preview_url =       "/".join([S3_HOST, preview_key])
        
        with SessionMakerSync() as session:
            
            chart = session.get(ChartDB, chart_id)
        
            is_same_bgm = chart.bgm_hash == converted_bgm_hash
            is_same_preview = chart.preview_hash == preview_hash
            
            if is_same_bgm and is_same_preview:
                session.refresh(chart, with_for_update=True)
                chart.original_bgm_hash = original_bgm_hash
                chart.conversion_status |= ChartConversionStatus.BGM_COMPLETE
                session.commit()
                return

            if not is_same_bgm:
                upload_list.append(UploadData(converted_bgm_key, converted_bgm.getvalue()))
                
                if chart.bgm_hash:
                    delete_list.append("/".join([chart_id, chart.bgm_hash]))
                
            if not is_same_preview:
                upload_list.append(UploadData(preview_key, preview.getvalue()))
                
                if chart.preview_hash:
                    delete_list.append("/".join([chart_id, chart.preview_hash]))
                    
            asyncio.run(upload_s3(upload_list))
            
            session.refresh(chart, with_for_update=True)
            
            if not is_same_bgm:
                chart.bgm_url = converted_bgm_url
                chart.bgm_hash = converted_bgm_hash
                
            if not is_same_preview:
                chart.preview_url = preview_url
                chart.preview_hash = preview_hash
                
            chart.original_bgm_hash = original_bgm_hash
            chart.conversion_status |= ChartConversionStatus.BGM_COMPLETE
            
            session.commit()
            
            if len(delete_list) != 0:
                asyncio.run(delete_s3(delete_list))
    
    finally:
        lock.release()
            

@celery_app.task(bind=True, queue="chart", max_retries=None)
def upload_chart(self, chart_id: str, original_chart: bytes):
    
    # 同じ譜面に対して変換タスクが同時に投げられた場合、1つずつ処理する
    lock = redis_client_sync.lock(
        LOCK_CONVERT_CHART_KEY.format(chart_id),
        timeout=LOCK_CONVERT_CHART_TIMEOUT
    )
    
    if not lock.acquire(blocking=False):
        raise self.retry(countdown=3)
    
    try:
        delete_list = []
        upload_list = []
        
        # 変換
        chart_format, level_data = asyncio.run(converter.convert_chart(original_chart))

        # 保存用の原本をzstdで圧縮する（変換には未圧縮の原本を使用）
        compressed_original_chart = zstd.compress(original_chart, level=3)

        # hashを計算する
        original_chart_hash = hashlib.sha1(original_chart).hexdigest()
        level_data_hash =     hashlib.sha1(level_data.getvalue()).hexdigest()
        
        # key
        original_chart_key = "/".join([chart_id, original_chart_hash])
        level_data_key =     "/".join([chart_id, level_data_hash])
        
        # 各ファイルのURL
        original_chart_url = "/".join([S3_HOST, original_chart_key])
        level_data_url =     "/".join([S3_HOST, level_data_key])
        
        with SessionMakerSync() as session:
            
            chart = session.get(ChartDB, chart_id)
            
            is_same_leveldata = chart.leveldata_hash == level_data_hash
            is_same_original_chart = chart.original_chart_hash == original_chart_hash
            
            if is_same_leveldata and is_same_original_chart:
                session.refresh(chart, with_for_update=True)
                chart.original_chart_hash = original_chart_hash
                chart.conversion_status |= ChartConversionStatus.CHART_COMPLETE
                session.commit()
                return
            
            if not is_same_leveldata:
                upload_list.append(UploadData(level_data_key, level_data.getvalue()))
                
                if chart.leveldata_hash:
                    delete_list.append("/".join([chart_id, chart.leveldata_hash]))
                
            if not is_same_original_chart:
                upload_list.append(UploadData(original_chart_key, compressed_original_chart))
                
                if chart.original_chart_hash:
                    delete_list.append("/".join([chart_id, chart.original_chart_hash]))
                    
            asyncio.run(upload_s3(upload_list))
            
            session.refresh(chart, with_for_update=True)
            
            if not is_same_original_chart:
                chart.chart_format = chart_format
                chart.original_chart_url = original_chart_url
                chart.original_chart_hash = original_chart_hash
                
            if not is_same_leveldata:
                chart.leveldata_url = level_data_url
                chart.leveldata_hash = level_data_hash
                
            chart.version = SonolusItemVersion.LEVEL_ITEM
            chart.conversion_status |= ChartConversionStatus.CHART_COMPLETE
            
            session.commit()
            
            if len(delete_list) != 0:
                asyncio.run(delete_s3(delete_list))
        
    finally:
        lock.release()


@celery_app.task(bind=True)
def upload_post_thumbnail(self, post_id: str, thumbnail: bytes):
    
    session = None
    delete_list = []
    
    try:
        # 500x500の形に直す
        converted_thumbnail = io.BytesIO()
        converter.prepare_jacket(thumbnail).save(converted_thumbnail, format="PNG", optimize=True)
        
        converted_thumbnail_hash = hashlib.sha1(converted_thumbnail.getvalue()).hexdigest()
        converted_thumbnail_key = "/".join([post_id, converted_thumbnail_hash])
        converted_thumbnail_url = "/".join([S3_HOST, converted_thumbnail_key])
        
        session = SessionMakerSync()
        
        post = session.get(PostItemDB, post_id)
        
        is_same_file = post.thumbnail_hash == converted_thumbnail_hash
        
        if (
            post.thumbnail_hash and
            not is_same_file
        ):
            delete_list.append(
                "/".join([post_id, post.thumbnail_hash])
            )
        
        post.thumbnail_url = converted_thumbnail_url
        post.thumbnail_hash = converted_thumbnail_hash
        
        if not is_same_file:
            asyncio.run(
                upload_s3([
                    UploadData(converted_thumbnail_key, converted_thumbnail.getvalue())
                ])
            )
        
        session.commit()
        session.close()
        session = None
        
        if (
            len(delete_list) != 0 and
            not is_same_file
        ):
            asyncio.run(delete_s3(delete_list))
        
    except Exception as ex:
        if session is not None:
            session.rollback()
            
    finally:
        if session is not None:
            session.close()


@celery_app.task(bind=True)
def upload_post_banner(self, post_id: str, banner: bytes):
    
    session = None
    delete_list = []
    
    try:
        # 1280x720(16:9)の形に直す
        converted_banner = io.BytesIO()
        converter.prepare_banner(banner).save(converted_banner, format="PNG", optimize=True)
        
        converted_banner_hash = hashlib.sha1(converted_banner.getvalue()).hexdigest()
        converted_banner_key = "/".join([post_id, converted_banner_hash])
        converted_banner_url = "/".join([S3_HOST, converted_banner_key])
        
        session = SessionMakerSync()
        
        post = session.get(PostItemDB, post_id)
        
        is_same_file = post.banner_hash == converted_banner_hash
        
        if (
            post.banner_hash and
            not is_same_file
        ):
            delete_list.append(
                "/".join([post_id, post.banner_hash])
            )
        
        post.banner_url = converted_banner_url
        post.banner_hash = converted_banner_hash

        if not is_same_file:
            asyncio.run(
                upload_s3([
                    UploadData(converted_banner_key, converted_banner.getvalue())
                ])
            )
        
        session.commit()
        session.close()
        session = None
        
        if (
            len(delete_list) != 0 and 
            not is_same_file
        ):
            asyncio.run(delete_s3(delete_list))
        
    except Exception as ex:
        if session is not None:
            session.rollback()
            
    finally:
        if session is not None:
            session.close()