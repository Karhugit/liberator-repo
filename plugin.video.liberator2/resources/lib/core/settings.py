# -*- coding: utf-8 -*-
import xbmcaddon

ADDON_ID = 'plugin.video.liberator2'


def _addon():
    return xbmcaddon.Addon(ADDON_ID)


def get_setting(setting_id, default=''):
    value = _addon().getSetting(setting_id)
    return value if value != '' else default


def set_setting(setting_id, value):
    _addon().setSetting(setting_id, str(value))


def get_bool(setting_id, default=False):
    val = get_setting(setting_id)
    if val == '':
        return default
    return val.lower() == 'true'


def get_int(setting_id, default=0):
    try:
        return int(get_setting(setting_id, str(default)))
    except (ValueError, TypeError):
        return default


def orac_base_url():
    address = get_setting('orac_address', '').strip()
    if not address:
        return ''
    port = get_setting('orac_port', '5555').strip() or '5555'
    if not address.startswith(('http://', 'https://')):
        address = f'http://{address}'
    host_part = address.split('://', 1)[-1].split('/')[0]
    if ':' not in host_part:
        address = f'{address.rstrip("/")}:{port}'
    return address.rstrip('/')


def trakt_user():
    return get_setting('trakt.user', '')


def orac_profile_enabled():
    return get_bool('orac_profile.enabled', False)


def orac_profile_name():
    return get_setting('orac_profile.name', '').strip()


PROFILE_MANAGED_KEYS = (
    'paginate.lists',
    'paginate.limit_addon',
    'paginate.limit_widgets',
    'widget_hide_watched',
    'widget_hide_next_page',
    'show_specials',
    'default_all_episodes',
    'nextep.include_unaired',
    'nextep.include_watchlists',
    'nextep.sort_key',
    'nextep.sort_descending',
    'episode_display',
    'single_ep_display',
    'single_ep_display_widget',
    'media_open_action.movie',
    'media_open_action.tvshow',
    'use_viewtypes',
    'autoplay_movies',
    'autoplay_episodes',
    'orac.strict_dedupe',
    'orac.use_local_files',
    'orac.allow_dv_only',
    'orac.skip_intro',
    'nextep.auto_prompt',
    'nextep.prompt_seconds',
    'sources.highlight_mode',
    'color.provider.realdebrid',
    'color.provider.premiumize',
    'color.provider.torbox',
    'color.provider.alldebrid',
    'color.provider.offcloud',
    'color.provider.easydebrid',
    'color.provider.easynews',
    'color.provider.local',
    'color.quality.4k',
    'color.quality.1080p',
    'color.quality.720p',
    'color.quality.sd',
)


def paginate(is_home=False):
    return get_bool('paginate.lists', True)


def page_limit(is_home=False):
    key = 'paginate.limit_widgets' if is_home else 'paginate.limit_addon'
    return get_int(key, 20)


def widget_hide_watched():
    return get_bool('widget_hide_watched', False)


def widget_hide_next_page():
    return get_bool('widget_hide_next_page', False)


def show_specials():
    return get_bool('show_specials', False)


def default_all_episodes():
    return get_int('default_all_episodes', 0)


def nextep_include_unaired():
    return get_bool('nextep.include_unaired', False)


def nextep_include_watchlists():
    return get_bool('nextep.include_watchlists', False)


def nextep_sort_key():
    return get_setting('nextep.sort_key', 'last_played')


def nextep_sort_descending():
    return get_bool('nextep.sort_descending', True)


EPISODE_TITLE_FORMATS = (
    (0, 'Show: 01x01 - Episode', 'Breaking Bad: 01x01 - Pilot'),
    (1, '01x01 - Episode', '01x01 - Pilot'),
    (2, 'Episode', 'Pilot'),
    (3, 'Show: S01E01 - Episode', 'Breaking Bad: S01E01 - Pilot'),
    (4, 'S01E01 - Episode', 'S01E01 - Pilot'),
    (5, 'Show: Episode S01E01', 'Breaking Bad: Pilot S01E01'),
)


def episode_title_format_label(fmt_id):
    try:
        idx = int(fmt_id)
    except (ValueError, TypeError):
        idx = 0
    for fid, label, _example in EPISODE_TITLE_FORMATS:
        if fid == idx:
            return label
    return EPISODE_TITLE_FORMATS[0][1]


def episode_display_format():
    return get_int('episode_display', 1)


def single_ep_display_format(is_external=False):
    if is_external:
        return get_int('single_ep_display_widget', 1)
    return get_int('single_ep_display', 0)


def format_episode_title(fmt_id, show_title, season_num, episode_num, ep_title, is_unaired=False):
    s = f'{int(season_num):02d}'
    e = f'{int(episode_num):02d}'
    show = (show_title or '').strip()
    ep = (ep_title or f'Episode {episode_num}').strip()
    try:
        fid = int(fmt_id)
    except (ValueError, TypeError):
        fid = 0

    format_table = {
        0: (f'{s}x{e} - {ep}', True),
        1: (f'{s}x{e} - {ep}', False),
        2: (ep, False),
        3: (f'S{s}E{e} - {ep}', True),
        4: (f'S{s}E{e} - {ep}', False),
        5: (f'{ep} S{s}E{e}', True),
    }
    ep_part, has_prefix = format_table.get(fid, (f'{s}x{e} - {ep}', True))
    if is_unaired:
        ep_part = f'[COLOR red][I]{ep_part}[/I][/COLOR]'
    if has_prefix and show:
        return f'{show}: {ep_part}'
    return ep_part


def media_open_action(media_type):
    if media_type == 'movie':
        return get_int('media_open_action.movie', 0)
    if media_type == 'tvshow':
        return get_int('media_open_action.tvshow', 0)
    return 0


def autoplay_enabled(media_type):
    if media_type == 'movie':
        return get_bool('autoplay_movies', False)
    return get_bool('autoplay_episodes', False)


def strict_dedupe():
    return get_bool('orac.strict_dedupe', False)


def use_local_files():
    return get_bool('orac.use_local_files', True)


def allow_dv_only():
    return get_bool('orac.allow_dv_only', True)


def skip_intro():
    return get_bool('orac.skip_intro', False)


def use_viewtypes():
    return get_bool('use_viewtypes', False)


DEFAULT_PROVIDER_COLORS = {
    'realdebrid': 'FF4ADE80',
    'premiumize': 'FFFF6B35',
    'torbox': 'FFA855F7',
    'alldebrid': 'FFFACC15',
    'offcloud': 'FF38BDF8',
    'easydebrid': 'FFF472B6',
    'easynews': 'FF22D3EE',
    'local': 'FF2DD4BF',
}

DEFAULT_QUALITY_COLORS = {
    '4k': 'FFD946EF',
    '1080p': 'FF38BDF8',
    '720p': 'FF4ADE80',
    'sd': 'FFFB923C',
}


def source_highlight_settings():
    return {
        'mode': get_setting('sources.highlight_mode', 'provider'),
        'providers': {k: get_setting(f'color.provider.{k}', v) for k, v in DEFAULT_PROVIDER_COLORS.items()},
        'qualities': {k: get_setting(f'color.quality.{k}', v) for k, v in DEFAULT_QUALITY_COLORS.items()},
    }
