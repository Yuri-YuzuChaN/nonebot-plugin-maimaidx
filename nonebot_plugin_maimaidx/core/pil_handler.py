"""本地绘图。"""

from nonebot.adapters.onebot.v11 import MessageSegment

from ..constants import (
    ACHIEVEMENT_LIST,
    COMBO_PLUS,
    COMBO_SP,
    RANK_PLUS,
    SYNC_D_SP,
    SYNC_PLUS,
    SYNC_SP,
)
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
from .image import (
    DrawPlateProgress,
    DrawPlateTable,
    DrawRatingTable,
    DrawScore,
    PlayerBest50,
    song_chart_banquet_info,
    song_chart_info,
    song_list,
    song_played_data,
    song_stats_data,
    tricolor_gradient_prism_plus,
)
from .merge.models import Category, NotPlayedResult, PlayedResult, Song
from .service import mai

PLAN_MAP: dict[str, tuple[int, int | float]] = {
    **{p: (0, ACHIEVEMENT_LIST[i - 1]) for i, p in enumerate(RANK_PLUS)},
    **{p: (1, i) for i, p in enumerate(COMBO_PLUS)},
    **{p: (2, i) for i, p in enumerate(SYNC_PLUS)},
}


def get_rows(count: int, row_size: int) -> int:
    if count == 0:
        return 0
    return (count + row_size - 1) // row_size


async def draw_song_stats_data(song: Song, level_index: int) -> MessageSegment:
    """
    绘制谱面数据

    Params:
        `song`: 曲目
        `level_index`: 等级索引
    Returns:
        `MessageSegment`
    """
    image = await song_stats_data(song, level_index)
    return MessageSegment.image(image)


async def draw_rating_table_text(level: str) -> MessageSegment:
    """
    绘制只有等级文本的等级定数表

    Params:
        `level`: 等级
    Returns:
        `MessageSegment`
    """
    table = DrawRatingTable(level, level_text=True)
    image = table.draw()
    return MessageSegment.image(image)


async def draw_song_list(songs: list[Song], page: int) -> MessageSegment:
    """
    绘制曲目列表

    Params:
        `songs`: 曲目列表
    Returns:
        `MessageSegment`
    """
    image = song_list(songs, page)
    return MessageSegment.image(image)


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
    b50 = PlayerBest50(user, player=player, best50=best50, is_username=bool(username))
    return MessageSegment.image(await b50.draw()) + MessageSegment.text(MESSAGE)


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
    image = song_played_data(
        user.service, user.theme, song=song, play_result=play_result
    )
    return MessageSegment.image(image) + MessageSegment.text(MESSAGE)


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
        image = song_chart_info(song, calc, is_full, best_list, theme)
    else:
        image = song_chart_banquet_info(song)
    return MessageSegment.image(image) + MessageSegment.text(MESSAGE)


@handle_errors
async def draw_rating_table(
    user: User, level: str, plan: str, plan_tuple: tuple[str, ...] | None = None
) -> MessageSegment:
    """
    绘制定数表

    Params:
        `user`: 用户 `User` 模型
        `level`: 定数
        `plan_tuple`: 指定计划
    Returns:
        `MessageSegment`
    """
    play_result = await get_rating_results(user, level, plan_tuple)
    table = DrawRatingTable(
        level, service=user.service, play_result=play_result, plan=plan_tuple
    )
    image = table.draw()
    return MessageSegment.image(image)


@handle_errors
async def draw_plate_table(
    user: User,
    version: str,
    plan: str,
    page: int,
) -> MessageSegment:
    """
    绘制完成表

    Params:
        `user`: 用户 `User` 模型
        `version`: 版本
        `plan`: 指定计划
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result, version_name = await get_plate_results(user, version)
    table = DrawPlateTable(
        user.service,
        play_result,
        plan=plan,
        version=version,
        version_name=version_name,
        page=page,
    )
    image = table.draw()
    return MessageSegment.image(image)


@handle_errors
async def draw_plate_progress(
    user: User,
    version: str,
    plan: str,
    page: int,
) -> MessageSegment:
    """
    绘制牌子完成进度

    Params:
        `user`: 用户 `User` 模型
        `version`: 版本
        `plan`: 指定计划
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result, version_name = await get_plate_results(user, version)
    table = DrawPlateProgress(
        user.service,
        play_result,
        plan=plan,
        version=version,
        version_name=version_name,
        page=page,
    )
    image = table.draw()
    return MessageSegment.image(image)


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
    background_bg = tricolor_gradient_prism_plus(1400, 960)
    ds = DrawScore(user.service, background_bg)

    image = ds.draw_rise(sd, sd_low_score, dx, dx_low_score, 960)

    return MessageSegment.image(image)


@handle_errors
async def draw_level_progress(
    user: User, level: str, plan: str, category: Category, page: int = 1
) -> MessageSegment:
    """
    绘制谱面等级进度

    Params:
        `user`: 用户 `User` 模型
        `level`: 等级
        `plan`: 评价等级
        `category`: 指定进度
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    play_result = await get_level_scores(user, level)
    played_map: dict[tuple[int, int], PlayedResult] = {
        (r.song_id, r.level_index): r for r in play_result if r.level == level
    }
    plan_type, plan_value = PLAN_MAP[plan]

    def check_status(res: PlayedResult) -> bool:
        if plan_type == 0:  # Achievement
            return res.achievements >= plan_value
        if plan_type == 1:  # Combo
            return bool(res.fc and COMBO_SP.index(res.fc) >= plan_value)
        if plan_type == 2:  # Sync
            if not res.fs:
                return False
            if res.fs in SYNC_D_SP:
                return SYNC_D_SP.index(res.fs) >= plan_value
            if res.fs in SYNC_SP:
                return SYNC_SP.index(res.fs) >= plan_value
            return False
        return False

    completed: list[PlayedResult] = []
    unfinished: list[PlayedResult] = []
    notplayed: list[NotPlayedResult] = []

    music_list = mai.total_list.by_plan(level)
    for song_id, difficulties in music_list.items():
        for _d in difficulties:
            res = played_map.get((song_id, _d.level_index))
            if res:
                if check_status(res):
                    completed.append(res)
                else:
                    unfinished.append(res)
            else:
                notplayed.append(
                    NotPlayedResult(
                        level_value=_d.level_value,
                        song_id=song_id,
                        level_index=_d.level_index,
                    )
                )

    sort_key = {0: "achievements", 1: "fc", 2: "fs"}.get(plan_type, "achievements")
    sort_default = 0 if plan_type == 0 else ""

    def _sort_value(res: PlayedResult):
        value = getattr(res, sort_key)
        return value if value is not None else sort_default

    completed.sort(key=_sort_value, reverse=True)
    unfinished.sort(key=_sort_value, reverse=True)
    notplayed.sort(key=lambda x: x.level_value, reverse=True)

    def get_played_rows(count: int) -> int:
        return max(4, get_rows(count, 5))

    def get_notplayed_rows(count: int) -> int:
        return max(4, get_rows(count, 20))

    if category == Category.DEFAULT:
        comp_limit = 60 if not unfinished and not notplayed else 30
        c_row = len(completed[:comp_limit])
        c_y = get_played_rows(c_row) * 109 + 140
        u_row = len(unfinished[:30])
        u_y = get_played_rows(u_row) * 109 + 140
        n_row = len(notplayed[:100])
        n_y = get_notplayed_rows(n_row) * 65 + 140

        background_bg = tricolor_gradient_prism_plus(1400, 150 + c_y + u_y + n_y)
        ds = DrawScore(user.service, background_bg)
        image = ds.draw_plan(
            level, completed, c_y, unfinished, u_y, notplayed, plan, comp_limit
        )
    elif category in [Category.COMPLETED, Category.UNFINISHED]:
        data = completed if category == Category.COMPLETED else unfinished
        per_page = 80
        total_page = max(1, (len(data) - 1) // per_page + 1)
        page = max(1, min(page, total_page))

        display_data = data[(page - 1) * per_page : page * per_page]
        y_size = get_played_rows(len(display_data)) * 109
        background_bg = tricolor_gradient_prism_plus(1400, 240 + y_size + 120)
        ds = DrawScore(user.service, background_bg)
        image = ds.draw_category(category, data, page, total_page)

    else:
        y_size = get_notplayed_rows(len(notplayed)) * 65
        height = 240 + y_size + 120
        height = max(height, 600)
        background_bg = tricolor_gradient_prism_plus(1400, height)
        ds = DrawScore(user.service, background_bg)
        image = ds.draw_category(category, notplayed)

    return MessageSegment.image(image)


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
    new_play_result = sorted(
        filter(
            (lambda x: x.level == rating)
            if isinstance(rating, str)
            else (lambda x: x.level_value == rating),
            play_result,
        ),
        key=lambda y: y.achievements,
        reverse=True,
    )

    result_sum = len(new_play_result)
    end_page = max(1, (result_sum + 79) // 80)
    page = max(1, min(page, end_page))

    to_page = 80 if page < end_page else (result_sum % 80 or 80)
    line = (to_page + 4) // 5
    if page < end_page:
        plc = line * 109 + 130 * 4
    else:
        multiplier = (to_page + 19) // 20
        actual_line = 4 if to_page <= 20 else line
        plc = actual_line * 109 + 130 * multiplier

    background_bg = tricolor_gradient_prism_plus(1400, 280 + plc)

    score = DrawScore(user.service, background_bg)
    image = score.draw_score_list(rating, new_play_result, page, end_page)
    return MessageSegment.image(image)
