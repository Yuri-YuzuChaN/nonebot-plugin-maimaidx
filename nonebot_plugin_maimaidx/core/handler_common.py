"""两种绘图方式共用的账号、查分和推荐逻辑。"""

import math
import random
import time

from nonebot.adapters.onebot.v11 import MessageSegment

from ..constants import (
    ACHIEVEMENT_LIST,
    ALL_VERSION,
    DX_CN_VERSION,
    VERSION_MAP,
)
from .clients.divingfish.client import DivingFishAPI
from .clients.divingfish.exceptions import (
    DivingFishBindingMismatchError,
    DivingFishNotAuthorizedError,
)
from .clients.divingfish.models import DeviceAuthorization, RecordsQueryRequest
from .clients.divingfish.oauth import (
    DivingFishOAuth,
    get_access_token,
    token_subject,
)
from .clients.exceptions import MusicNotPlayError, NotMusicRecommendationError
from .clients.lxns.client import LxnsAPI, OAuth2
from .clients.lxns.models import BaseToken, OAuth2Token, SongType
from .database.qq import User, update_user
from .handler_error import handle_errors
from .image import text_to_bytes_io
from .merge.models import (
    Best50,
    NotPlayedResult,
    PlayedResult,
    Player,
    RiseResult,
    ServiceName,
    Song,
    Theme,
)
from .merge.play_result import df_to_playresult, lxns_to_playresult
from .merge.player import df_to_best50, df_to_player, lxns_to_best50
from .service import mai
from .utils.calc import compute_rating

MESSAGE = "可使用「主题」指令更换主题，「数据源」指令更换指定查分器。"

RISE_ACHIEVEMENT_LIST = ACHIEVEMENT_LIST[-4:]


def get_token(user: User) -> BaseToken:
    """
    获取用户 token

    Params:
        `user`: 用户 `User` 模型
    Returns:
        `BaseToken`
    """
    return BaseToken(access_token=user.access_token, refresh_token=user.refresh_token)


async def get_friend_code(
    qqid: int,
    token: OAuth2Token | BaseToken,
) -> int:
    """
    获取好友码

    Params:
        `qqid`: 用户QQ
        `token`: 用户 `token`
    Returns:
        `int`
    """
    api = LxnsAPI(qqid, token=token)
    player = await api.player()
    return player.friend_code


async def bind_lxns(user: User, code: str) -> str:
    """
    绑定落雪查分器

    Params:
        `user`: 用户 `User` 模型
        `code`: 授权码
    Returns:
        `str`
    """
    oauth = OAuth2()
    token = await oauth.fetch_token(code)
    friend_code = await get_friend_code(user.qqid, token)
    update = await update_user(user.qqid, friend_code=friend_code, token=token)
    if update is None:
        result = "数据库错误。"
    else:
        result = "授权完成。"
    return result


async def bind_divingfish(qqid: int) -> DeviceAuthorization:
    """
    发起水鱼查分器绑定，返回给用户点开的授权信息

    Params:
        `qqid`: 用户QQ
    Returns:
        `DeviceAuthorization`
    """
    return await DivingFishOAuth().device_authorization(qqid)


async def complete_divingfish_binding(qqid: int, code: str) -> None:
    """
    用用户发回来的确认码完成水鱼绑定，并核对这次绑定确实落在这个 QQ 上

    「发起绑定的人」和「把码发回来的人」是不是同一个，由三道检查合起来保证：

    1. `pending_binding` 的会话——码必须由发起绑定的那个 QQ 发回来，
       别人发的连这一步都进不来；
    2. 兑换时把这个 QQ 的标识一并送给水鱼，由它比对发起绑定时提交的那个。
       这道是权威的，且对不上时不会消费掉那串码；
    3. 兑换之后再用这个 QQ 换一次票，比对账号是不是同一个。

    第 3 道是兜底：水鱼若还是没有第 2 道校验的版本，它就是唯一的一道。
    换不到票，说明这个 QQ 根本没完成过授权；换到了但账号对不上，说明这个
    QQ 早先绑过，而这次的码属于另一个人。

    Params:
        `qqid`: 用户QQ
        `code`: 用户发回来的确认码
    """
    redeemed = await DivingFishOAuth().redeem(qqid, code)
    try:
        access_token = await get_access_token(qqid, refresh=True)
    except DivingFishNotAuthorizedError as error:
        raise DivingFishBindingMismatchError from error

    if redeemed.sub and token_subject(access_token) != redeemed.sub:
        raise DivingFishBindingMismatchError


async def get_best50(
    user: User, *, username: str | None = None, all_perfect: bool = False
) -> tuple[Player, Best50]:
    """
    获取用户 Best50 数据

    Params:
        `user`: 用户 `User` 模型
        `username`: 用户名（仅Diving-Fish）
        `all_perfect`: 绘制AP
    Returns:
        `tuple[Player, Best50]`
    """
    if user.service == ServiceName.DIVINGFISH:
        api = DivingFishAPI(user.qqid, username)
        if all_perfect:
            userinfo = await api.query_user_records(
                RecordsQueryRequest(fullcombo=["ap", "app"])
            )
        else:
            userinfo = await api.query_user_b50()
        player = df_to_player(userinfo)
        best50 = df_to_best50(userinfo)
    elif user.service == ServiceName.LXNS:
        token = get_token(user)
        api = LxnsAPI(user.qqid, token)
        player = await api.player()
        if all_perfect:
            obj = await api.ap50(player.friend_code)
        else:
            obj = await api.best50()
        best50 = lxns_to_best50(obj)
    else:
        raise ValueError

    return player, best50


async def get_player_result(
    user: User, query: RecordsQueryRequest | None = None
) -> list[PlayedResult]:
    """
    获取游玩成绩

    Params:
        `user`: 用户 `User` 模型
        `plate`: 牌子
    Returns:
        `list[PlayedResult]`
    """
    if user.service == ServiceName.DIVINGFISH:
        api = DivingFishAPI(user.qqid)
        result = await api.query_user_records(query)
        data = result.records
        play_result = df_to_playresult(data)
    elif user.service == ServiceName.LXNS:
        token = get_token(user)
        api = LxnsAPI(user.qqid, token)
        data = await api.all_best()
        play_result = lxns_to_playresult(data)
    else:
        raise ValueError
    return play_result


def get_rise_score_list(
    old_records: dict[tuple[int, int], PlayedResult],
    type: SongType,
    play_result: list[PlayedResult],
    level: str | None = None,
    score: int | None = None,
) -> tuple[list[RiseResult], int]:
    """
    随机获取加分曲目

    Params:
        `type`: 版本
        `info`: 游玩成绩列表
        `level`: 等级
        `score`: 分数
    Returns:
        `Tuple[List[RiseScore], int]`
    """
    capacity = 15 if type == SongType.DX else 35
    lowest_ra = (
        min(p.rating for p in play_result) if len(play_result) >= capacity else 0
    )
    best_records = {(p.song_id, p.level_index): p for p in play_result}
    target_rise = max(score or 1, 1)

    max_ra_coefficient = ACHIEVEMENT_LIST[-1] / 100 * 22.4
    min_ds = math.ceil((lowest_ra + target_rise) / max_ra_coefficient * 10) / 10
    ds = None if level is not None or lowest_ra == 0 else (min_ds, min_ds + 1)

    new_version = list(DX_CN_VERSION.values())[-1][-1]

    version = (
        new_version
        if type == SongType.DX
        else ALL_VERSION[: ALL_VERSION.index(new_version)]
    )

    songs = mai.total_list.filter(
        level=level, level_value=ds, version_str=version, all_diff=False
    )
    rise_result: list[RiseResult] = []

    for song in songs:
        song_id = song.song_id
        if song_id >= 100000:
            continue
        for diff in song.difficulties:
            chart_key = (song_id, diff.level_index)
            old_result = best_records.get(chart_key) or old_records.get(chart_key)
            if old_result and old_result.achievements >= 100.5:
                continue

            old_ra = (
                best_records[chart_key].rating
                if chart_key in best_records
                else lowest_ra
            )

            for achievements in RISE_ACHIEVEMENT_LIST:
                new_ra, new_rate = compute_rating(
                    diff.level_value, achievements, israte=True
                )

                if new_ra - old_ra < target_rise:
                    continue
                if old_result and new_ra <= old_result.rating:
                    continue

                rise = RiseResult(
                    song_id=song_id,
                    song_name=song.song_name,
                    level_index=diff.level_index,
                    type=song.type,
                    rating=new_ra,
                    achievements=achievements,
                    rate=new_rate.lower(),
                    level_value=diff.level_value,
                    old_rating=old_result.rating if old_result else 0,
                    old_achievements=old_result.achievements if old_result else 0,
                    old_rate=(
                        old_result.rate.value if old_result and old_result.rate else "d"
                    ),
                )
                rise_result.append(rise)
                break

    sampled = random.sample(rise_result, min(len(rise_result), 5))
    sampled.sort(key=lambda x: x.level_value, reverse=True)

    return sampled, lowest_ra


@handle_errors
async def get_mai_what(user: User) -> Song | None:
    """
    随机获取曲目

    Params:
        `user`: 用户 `User` 模型
    Returns:
        `Song | None`
    """
    _, best50 = await get_best50(user)
    r = random.randint(0, 1)
    _ra = 0
    ignore = []
    if r == 0:
        if sd := best50.sd:
            ignore = [m.song_id for m in sd if m.achievements < 100.5]
            _ra = sd[-1].rating
    else:
        if dx := best50.dx:
            ignore = [m.song_id for m in dx if m.achievements < 100.5]
            _ra = dx[-1].rating
    if _ra != 0:
        ds = round(_ra / 22.4, 1)
        music_list = mai.total_list.filter(level_value=(ds, ds + 1))
        music_list = [m for m in music_list if int(m.song_id) not in ignore]
        if not music_list:
            return None
        return random.choice(music_list)
    return None


@handle_errors
async def draw_rating_ranking(name: str, page: int) -> MessageSegment:
    """
    查看查分器排行榜（仅Diving-Fish）

    Params:
        `name`: 查分器用户名
        `page`: 页数
    Returns:
        `MessageSegment`
    """
    api = DivingFishAPI()
    rank_data = await api.rating_ranking()
    user_rows = len(rank_data)
    current_time = time.strftime("%Y-%m-%d %H:%M:%S")

    if name:
        found_data = next(
            (
                (idx + 1, r.username)
                for idx, r in enumerate(rank_data)
                if r.username.lower() == name
            ),
            None,
        )
        if found_data:
            rank_index, nickname = found_data
            data = (
                f"截止至「{current_time}」玩家「{nickname}」\n"
                f"在查分器已注册用户 RA 排行第「{rank_index}」位"
            )
        else:
            data = f"未在查分器排行榜前「{user_rows}」名中找到玩家「{name}」"
        return data

    per_page = 50
    total_pages = (user_rows + per_page - 1) // per_page

    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, user_rows)

    header = f"截止至「{current_time}」，查分器已注册用户 RA 排行：\n"
    lines = [
        f"No.{i:02d}.「{r.ra}」 {r.username}"
        for i, r in enumerate(rank_data[start_idx:end_idx], start=start_idx + 1)
    ]
    footer = f"\n第「{page} / {total_pages}」页，共「{user_rows}」名玩家"

    full_msg = header + "\n".join(lines) + footer
    return MessageSegment.image(text_to_bytes_io(full_msg))


async def get_song_results(
    user: User, song: Song
) -> list[PlayedResult | NotPlayedResult]:
    """获取单曲各难度的游玩成绩。"""
    if user.service == ServiceName.DIVINGFISH:
        api = DivingFishAPI(user.qqid)
        data = await api.query_user_records(RecordsQueryRequest(song_id=song.song_id))
        if not data.records:
            raise MusicNotPlayError

        play_result = df_to_playresult(data.records, song=song)
    elif user.service == ServiceName.LXNS:
        token = get_token(user)
        api = LxnsAPI(user.qqid, token)
        if song.song_id < 10000:
            song_type = SongType.STANDARD
        elif song.song_id < 100000:
            song_type = SongType.DX
        else:
            song_type = SongType.UTAGE
        song_id = song.song_id % 10000

        data = await api.song_bests(song_id, song_type)
        if not data:
            raise MusicNotPlayError

        play_result = lxns_to_playresult(data, song=song)
    else:
        raise ValueError
    return play_result


async def get_chart_best(
    song: Song, user: User | None
) -> tuple[Theme, bool, bool, list[PlayedResult]]:
    """获取谱面信息所需的主题、是否计算 Rating、列表是否已满及对应成绩。"""
    if user is None:
        return Theme.PRISM_PLUS, False, False, []

    try:
        if user.service == ServiceName.DIVINGFISH:
            api = DivingFishAPI(user.qqid)
            best50 = df_to_best50(await api.query_user_b50())
        elif user.service == ServiceName.LXNS:
            api = LxnsAPI(user.qqid, get_token(user))
            best50 = lxns_to_best50(await api.best50())
        else:
            raise ValueError
        best_list = best50.dx if song.isnew else best50.sd
        return user.theme, True, len(best_list) == (15 if song.isnew else 35), best_list
    except Exception:
        # 查分器不可用时仍可查看谱面信息。
        return user.theme, False, False, []


async def get_rating_results(
    user: User, level: str, plan_tuple: tuple[str, ...] | None
) -> list[PlayedResult]:
    """按照完成目标查询等级成绩。"""
    fc = list(plan_tuple) if plan_tuple and "app" in plan_tuple else None
    fs = list(plan_tuple) if plan_tuple and "fsdp" in plan_tuple else None
    return await get_player_result(
        user, RecordsQueryRequest(level=level, fullcombo=fc, fullsync=fs)
    )


async def get_plate_results(user: User, version: str) -> tuple[list[PlayedResult], str]:
    versions, version_name = VERSION_MAP[version]
    scores = await get_player_result(user, RecordsQueryRequest(version=versions))
    return scores, version_name


async def get_level_scores(user: User, rating: str | float) -> list[PlayedResult]:
    query = (
        RecordsQueryRequest(level=rating)
        if isinstance(rating, str)
        else RecordsQueryRequest(level_value=rating)
    )
    return await get_player_result(user, query)


async def get_rise_recommendations(
    user: User, level: str | None, score: int | None
) -> tuple[list[RiseResult], int, list[RiseResult], int]:
    _, best50 = await get_best50(user)
    play_result = await get_player_result(user)

    old_records = {(v.song_id, v.level_index): v for v in play_result}

    sd, sd_low_score = get_rise_score_list(
        old_records, SongType.STANDARD, best50.sd, level, score
    )
    dx, dx_low_score = get_rise_score_list(
        old_records, SongType.DX, best50.dx, level, score
    )

    if not sd and not dx:
        raise NotMusicRecommendationError

    return sd, sd_low_score, dx, dx_low_score
