"""指令和别名推送共用的入口，加载插件时按配置选择绘图实现。"""

from ..config import maiconfig
from .handler_common import (
    bind_divingfish,
    bind_lxns,
    complete_divingfish_binding,
    draw_rating_ranking,
    get_best50,
    get_friend_code,
    get_mai_what,
    get_player_result,
    get_rise_score_list,
    get_token,
)
from .service import mai

if maiconfig.chromium_mode:
    from . import new_handler as _backend
else:
    from . import pil_handler as _backend

draw_song_stats_data = _backend.draw_song_stats_data
draw_rating_table_text = _backend.draw_rating_table_text
draw_song_list = _backend.draw_song_list
draw_best50 = _backend.draw_best50
draw_played_data = _backend.draw_played_data
draw_chart_info = _backend.draw_chart_info
draw_rating_table = _backend.draw_rating_table
draw_plate_table = _backend.draw_plate_table
draw_plate_progress = _backend.draw_plate_progress
draw_rise_score_list = _backend.draw_rise_score_list
draw_level_progress = _backend.draw_level_progress
draw_level_score_list = _backend.draw_level_score_list

__all__ = [
    "bind_divingfish",
    "bind_lxns",
    "complete_divingfish_binding",
    "draw_best50",
    "draw_chart_info",
    "draw_level_progress",
    "draw_level_score_list",
    "draw_plate_progress",
    "draw_plate_table",
    "draw_played_data",
    "draw_rating_ranking",
    "draw_rating_table",
    "draw_rating_table_text",
    "draw_rise_score_list",
    "draw_song_list",
    "draw_song_stats_data",
    "get_best50",
    "get_friend_code",
    "get_mai_what",
    "get_player_result",
    "get_rise_score_list",
    "get_token",
    "mai",
]
