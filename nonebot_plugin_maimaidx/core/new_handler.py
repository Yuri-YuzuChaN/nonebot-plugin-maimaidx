"""Chromium 模板绘图。"""

from nonebot.adapters.onebot.v11 import MessageSegment

from .database.qq import User
from .handler_common import (
    MESSAGE,
    get_best50,
    get_chart_best,
    get_level_scores,
    get_plate_results,
    get_rating_results,
    get_rise_recommendations,
    get_song_results,
)
from .handler_error import handle_errors
from .image import song_chart_banquet_info
from .merge.models import Category, Song
from .picture.params import (
    Best50Params,
    ChartInfoParams,
    ChartStatsParams,
    InfoParams,
    PlateTableCompletionParams,
    PlateTableProgressParams,
    RatingTableCompletionParams,
    RatingTableParams,
    RatingTableProgressParams,
    RiseParams,
    ScoreListParams,
    SongListParams,
)
from .service import mai
from .tool import render


async def draw_song_stats_data(song: Song, level_index: int) -> MessageSegment:
    """
    绘制谱面数据

    Params:
        `song`: 曲目
        `level_index`: 等级索引
    Returns:
        `MessageSegment`
    """
    params = ChartStatsParams(song=song, level_index=level_index)
    data = await render("/chart/stats", params.model_dump_json())
    return MessageSegment.image(data)


async def draw_rating_table_text(level: str) -> MessageSegment:
    """
    绘制定数表

    Params:
        `level`: 等级
    Returns:
        `MessageSegment`
    """
    params = RatingTableParams(data=mai.total_level_data[level], level=level)
    data = await render("/table/rating/list", params.model_dump_json())
    return MessageSegment.image(data)


async def draw_song_list(songs: list[Song], page: int) -> MessageSegment:
    """
    绘制曲目列表

    Params:
        `songs`: 曲目列表
    Returns:
        `MessageSegment`
    """
    params = SongListParams(songs=songs, page=page)
    data = await render("/song", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_best50(
    user: User,
    *,
    username: str | None = None,
    all_perfect: bool = False,
) -> MessageSegment:
    """
    绘制best50

    Params:
        `user`: 用户 `User` 模型
        `username`: 用户名
        `all_perfect`: 绘制AP
    Returns:
        `MessageSegment`
    """
    player, best50 = await get_best50(user, username=username, all_perfect=all_perfect)

    params = Best50Params(player=player, best50=best50, service=user.service)
    data = await render("/best50", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_played_data(user: User, song: Song) -> MessageSegment:
    """
    绘制单曲游玩成绩

    Params:
        `user`: 用户 `User` 模型
        `song`: 曲目
    Returns:
        `MessageSegment`
    """
    play_result = await get_song_results(user, song)
    params = InfoParams(
        theme=user.theme, service=user.service, song=song, play_result=play_result
    )
    data = await render("/score/info", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_chart_info(song: Song, user: User | None = None) -> MessageSegment:
    """
    绘制谱面信息

    Params:
        `song`: 曲目
        `user`: 用户 `User` 模型
    Returns:
        `MessageSegment`
    """
    if song.song_id < 100000:
        theme, calc, is_full, best_list = await get_chart_best(song, user)
        params = ChartInfoParams(
            theme=theme,
            song=song,
            calc=calc,
            is_full=is_full,
            best_list=best_list,
        )
        data = await render("/chart/info", params.model_dump_json())
    else:
        data = song_chart_banquet_info(song)
    return MessageSegment.image(data) + MessageSegment.text(MESSAGE)


@handle_errors
async def draw_rating_table(
    user: User,
    level: str,
    plan: str,
    plan_tuple: tuple[str, ...] | None = None,
    *,
    incomplete: bool = False,
) -> MessageSegment:
    """
    绘制定数完成表或未完成表

    Params:
        `user`: 用户 `User` 模型
        `level`: 定数
        `plan`: 指定计划
        `incomplete`: 是否只展示未达成目标的谱面
    Returns:
        `MessageSegment`
    """
    play_result = await get_rating_results(user, level, plan_tuple)
    if incomplete:
        route = "/table/rating/incomplete"
    else:
        route = "/table/rating/completion"

    params = RatingTableCompletionParams(
        data=mai.total_level_data[level],
        level=level,
        scores=play_result,
        target=plan or "sss",
    )
    data = await render(route, params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_plate_table(
    user: User,
    version: str,
    plan: str,
    page: int,
) -> MessageSegment:
    """
    绘制牌子完成表

    Params:
        `user`: 用户 `User` 模型
        `version`: 版本
        `plan`: 指定计划
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result, _ = await get_plate_results(user, version)
    params = PlateTableCompletionParams(
        scores=play_result,
        version=version,
        plan=plan,
        page=page,
    )
    data = await render("/table/plate/completion", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_plate_progress(user: User, version: str, plan: str) -> MessageSegment:
    """
    绘制牌子完成进度

    Params:
        `user`: 用户 `User` 模型
        `version`: 版本
        `plan`: 指定计划
    Returns:
        `MessageSegment`
    """
    play_result, _ = await get_plate_results(user, version)
    params = PlateTableProgressParams(scores=play_result, version=version, plan=plan)
    data = await render("/table/plate/progress", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_rise_score_list(
    user: User,
    level: str | None = None,
    score: int | None = None,
) -> MessageSegment:
    """
    绘制上分推荐表

    Params:
        `user`: 用户 `User` 模型
        `username`: 查分器用户名
        `level`: 定数
        `score`: 分数
    Returns:
        `MessageSegment`
    """
    sd, sd_low_score, dx, dx_low_score = await get_rise_recommendations(
        user, level, score
    )
    params = RiseParams(
        sd=sd, sd_low_score=sd_low_score, dx=dx, dx_low_score=dx_low_score
    )
    data = await render("/score/rise", params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_level_progress(
    user: User, level: str, plan: str, category: Category, page: int
) -> MessageSegment:
    """
    绘制谱面等级进度

    Params:
        `user`: 用户 `User` 模型
        `level`: 等级
        `plan`: 评价等级
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result = await get_level_scores(user, level)

    if category == Category.COMPLETED:
        route = "/table/rating/progress"
    elif category == Category.UNFINISHED:
        route = "/table/rating/progress/incomplete"
    else:
        raise

    params = RatingTableProgressParams(
        data=mai.total_level_data[level],
        level=level,
        scores=play_result,
        target=plan,
        page=page,
    )
    data = await render(route, params.model_dump_json())
    return MessageSegment.image(data)


@handle_errors
async def draw_level_score_list(
    user: User,
    rating: str | float,
    page: int = 1,
) -> MessageSegment:
    """
    绘制分数列表

    Params:
        `rating`: 等级或定数
        `user`: 用户 `User` 模型
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result = await get_level_scores(user, rating)
    params = ScoreListParams(scores=play_result, page=page)
    data = await render("/score/scorelist", params.model_dump_json())
    return MessageSegment.image(data)
