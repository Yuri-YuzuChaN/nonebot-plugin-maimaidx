from pydantic import BaseModel

from ..merge.models import (
    Best50,
    NotPlayedResult,
    PlayedResult,
    Player,
    RiseResult,
    ServiceName,
    SimpleSong,
    Song,
    Theme,
)


class ServiceParams(BaseModel):
    """服务"""

    service: ServiceName


class ThemeParams(BaseModel):
    """主题"""

    theme: Theme


class Best50Params(ServiceParams):
    """b50"""

    player: Player
    best50: Best50


class ChartInfoParams(ThemeParams):
    """谱面信息"""

    song: Song
    calc: bool = False
    is_full: bool = False
    best_list: list[PlayedResult]


class ChartStatsParams(BaseModel):
    """谱面统计"""

    song: Song
    level_index: int


class InfoParams(ServiceParams, ThemeParams):
    """游玩详情"""

    song: Song
    play_result: list[PlayedResult | NotPlayedResult]


class RatingTableBaseParams(BaseModel):
    """定数表基类"""

    data: dict[str, list[SimpleSong]]
    level: str


class RatingTableParams(RatingTableBaseParams):
    """定数表"""


class RatingTableCompletionParams(RatingTableBaseParams):
    """定数完成表"""

    scores: list[PlayedResult]
    target: str = "sss"


class RatingTableProgressParams(RatingTableCompletionParams):
    """定数进度表"""

    page: int = 1


class PlateTableBaseParams(BaseModel):
    """牌子基类"""

    scores: list[PlayedResult]
    version: str
    plan: str


class PlateTableCompletionParams(PlateTableBaseParams):
    """牌子完成表"""

    page: int = 1


class PlateTableProgressParams(PlateTableBaseParams):
    """牌子进度表"""


class ScoreListParams(BaseModel):
    """分数列表"""

    scores: list[PlayedResult]
    page: int = 1


class SongListParams(BaseModel):
    """曲目列表"""

    songs: list[Song]
    page: int = 1


class RiseParams(BaseModel):
    """上分推荐表"""

    sd: list[RiseResult]
    sd_low_score: int
    dx: list[RiseResult]
    dx_low_score: int
