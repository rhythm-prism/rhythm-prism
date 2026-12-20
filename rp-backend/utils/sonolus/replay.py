import sqlalchemy as sql
from sqlalchemy.orm import selectinload, joinedload
from sonolus_models import (
    ReplayItem,
    SonolusResourceLocator,
    Tag
)

from db.models import (
    ReplayItem as ReplayItemDB,
    Chart as ChartDB,
    ChartTag as ChartTagDB,
    EngineItem as EngineItemDB,
    BackgroundItem as BackgroundItemDB,
    SkinItem as SkinItemDB,
    EffectItem as EffectItemDB,
    ParticleItem as ParticleItemDB,
    User as UserDB
)
from utils.sonolus.level import to_level_item


def get_replay_stmt_base():
    stmt = sql.select(ReplayItemDB)\
              .options(
                selectinload(ReplayItemDB.tags),
                joinedload(ReplayItemDB.chart).options(
                    joinedload(ChartDB.author_user).selectinload(UserDB.tags),
                    selectinload(ChartDB.tags).joinedload(ChartTagDB.tag_master),
                    joinedload(ChartDB.background_item).options(
                        joinedload(BackgroundItemDB.author_user).selectinload(UserDB.tags),
                        selectinload(BackgroundItemDB.tags),
                    ),
                    joinedload(ChartDB.engine_item).options(
                        joinedload(EngineItemDB.author_user).selectinload(UserDB.tags),
                        selectinload(EngineItemDB.tags),
                        joinedload(EngineItemDB.skin_item).options(
                            joinedload(SkinItemDB.author_user).selectinload(UserDB.tags),
                            selectinload(SkinItemDB.tags),
                        ),
                        joinedload(EngineItemDB.background_item).options(
                            joinedload(BackgroundItemDB.author_user).selectinload(UserDB.tags),
                            selectinload(BackgroundItemDB.tags),
                        ),
                        joinedload(EngineItemDB.effect_item).options(
                            joinedload(EffectItemDB.author_user).selectinload(UserDB.tags),
                            selectinload(EffectItemDB.tags),
                        ),
                        joinedload(EngineItemDB.particle_item).options(
                            joinedload(ParticleItemDB.author_user).selectinload(UserDB.tags),
                            selectinload(ParticleItemDB.tags),
                        ),
                    ),
                ),
              )
    return stmt

def to_replay_item(replay: ReplayItemDB) -> ReplayItem:
    name = replay.id
    version = replay.version
    title = replay.title if replay.title is not None else ""
    subtitle = replay.subtitle if replay.subtitle is not None else ""
    author = replay.author if replay.author is not None else ""
    description = replay.description if replay.description is not None else ""

    tags = [
        Tag(
            title = tag.title,
            icon = tag.icon
        )
        for tag in replay.tags
    ]

    level = to_level_item(replay.chart)

    data = SonolusResourceLocator(
        hash = replay.data_hash,
        url = replay.data_url
    )

    configuration = SonolusResourceLocator(
        hash = replay.configuration_hash,
        url = replay.configuration_url
    )

    return ReplayItem(
        name = name,
        version = version,
        title = title,
        subtitle = subtitle,
        author = author,
        description = description,
        tags = tags,
        level = level,
        data = data,
        configuration = configuration
    )
