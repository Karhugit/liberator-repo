# -*- coding: utf-8 -*-
"""Filter-based Internal Index Builder dialog for Liberator 2."""
import json
import re
from datetime import datetime

from core.kodi import (
    container_refresh,
    dialog_confirm,
    dialog_input,
    dialog_multiselect,
    dialog_ok,
    dialog_select,
    get_icon,
    logger,
    notification,
)
from orac.client import OracClientError, get_orac_client
from windows.base import BaseDialog

MOVIE_GENRES = [
    {'name': 'Action', 'id': '28'},
    {'name': 'Adventure', 'id': '12'},
    {'name': 'Animation', 'id': '16'},
    {'name': 'Comedy', 'id': '35'},
    {'name': 'Crime', 'id': '80'},
    {'name': 'Documentary', 'id': '99'},
    {'name': 'Drama', 'id': '18'},
    {'name': 'Family', 'id': '10751'},
    {'name': 'Fantasy', 'id': '14'},
    {'name': 'History', 'id': '36'},
    {'name': 'Horror', 'id': '27'},
    {'name': 'Music', 'id': '10402'},
    {'name': 'Mystery', 'id': '9648'},
    {'name': 'Romance', 'id': '10749'},
    {'name': 'Science Fiction', 'id': '878'},
    {'name': 'TV Movie', 'id': '10770'},
    {'name': 'Thriller', 'id': '53'},
    {'name': 'War', 'id': '10752'},
    {'name': 'Western', 'id': '37'},
]

TVSHOW_GENRES = [
    {'name': 'Action & Adventure', 'id': '10759'},
    {'name': 'Animation', 'id': '16'},
    {'name': 'Comedy', 'id': '35'},
    {'name': 'Crime', 'id': '80'},
    {'name': 'Documentary', 'id': '99'},
    {'name': 'Drama', 'id': '18'},
    {'name': 'Family', 'id': '10751'},
    {'name': 'Kids', 'id': '10762'},
    {'name': 'Mystery', 'id': '9648'},
    {'name': 'News', 'id': '10763'},
    {'name': 'Reality', 'id': '10764'},
    {'name': 'Sci-Fi & Fantasy', 'id': '10765'},
    {'name': 'Soap', 'id': '10766'},
    {'name': 'Talk', 'id': '10767'},
    {'name': 'War & Politics', 'id': '10768'},
    {'name': 'Western', 'id': '37'},
]

DISCOVER_ITEMS = {
    'with_lists': {
        'label': 'Lists',
        'key': 'with_lists',
        'filter_key': 'with_lists',
        'icon': 'lists',
        'type': 'list',
    },
    'with_genres': {
        'label': 'With Genres',
        'key': 'with_genres',
        'filter_key': 'with_genres',
        'icon': 'genres',
        'type': 'genre',
    },
    'without_genres': {
        'label': 'Without Genres',
        'key': 'without_genres',
        'filter_key': 'without_genres',
        'icon': 'genres',
        'type': 'genre',
    },
    'with_tags': {
        'label': 'With Tags',
        'key': 'with_tags',
        'filter_key': 'with_tags',
        'icon': 'lists',
        'type': 'tag',
    },
    'min_year': {
        'label': 'Min Year',
        'key': 'min_year',
        'filter_key': 'min_year',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'movie',
    },
    'max_year': {
        'label': 'Max Year',
        'key': 'max_year',
        'filter_key': 'max_year',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'movie',
    },
    'min_first_aired_year': {
        'label': 'Min First Aired Year',
        'key': 'min_first_aired_year',
        'filter_key': 'min_first_aired_year',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'tvshow',
    },
    'max_first_aired_year': {
        'label': 'Max First Aired Year',
        'key': 'max_first_aired_year',
        'filter_key': 'max_first_aired_year',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'tvshow',
    },
    'min_runtime': {
        'label': 'Min Runtime (mins)',
        'key': 'min_runtime',
        'filter_key': 'min_runtime',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'movie',
    },
    'max_runtime': {
        'label': 'Max Runtime (mins)',
        'key': 'max_runtime',
        'filter_key': 'max_runtime',
        'icon': 'discover',
        'type': 'input',
        'media_type': 'movie',
    },
    'min_rating': {
        'label': 'Min Rating',
        'key': 'min_rating',
        'filter_key': 'min_rating',
        'icon': 'trending',
        'type': 'input',
    },
    'min_votes': {
        'label': 'Min Votes',
        'key': 'min_votes',
        'filter_key': 'min_votes',
        'icon': 'trending',
        'type': 'input',
        'media_type': 'tvshow',
    },
    'country': {
        'label': 'Country',
        'key': 'country',
        'filter_key': 'country',
        'icon': 'discover',
        'type': 'input',
    },
    'language': {
        'label': 'Language',
        'key': 'language',
        'filter_key': 'language',
        'icon': 'discover',
        'type': 'select_language',
    },
    'certification': {
        'label': 'Certification',
        'key': 'certification',
        'filter_key': 'certification',
        'icon': 'settings',
        'type': 'input',
    },
    'network': {
        'label': 'Network',
        'key': 'network',
        'filter_key': 'network',
        'icon': 'tv',
        'type': 'input',
        'media_type': 'tvshow',
    },
    'release_date_gte': {
        'label': 'Release Date >=',
        'key': 'release_date_gte',
        'filter_key': 'release_date.gte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'movie',
    },
    'release_date_lte': {
        'label': 'Release Date <=',
        'key': 'release_date_lte',
        'filter_key': 'release_date.lte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'movie',
    },
    'status': {
        'label': 'Status',
        'key': 'status',
        'filter_key': 'status',
        'icon': 'settings',
        'type': 'multi_select',
        'media_type': 'tvshow',
        'options': [
            {'name': 'Returning Series', 'value': 'returning series'},
            {'name': 'Ended', 'value': 'ended'},
            {'name': 'In Production', 'value': 'in production'},
            {'name': 'Canceled', 'value': 'canceled'},
            {'name': 'Pilot', 'value': 'pilot'},
        ],
    },
    'dropped': {
        'label': 'Dropped',
        'key': 'dropped',
        'filter_key': 'dropped',
        'icon': 'settings',
        'type': 'select',
        'media_type': 'tvshow',
        'options': [
            {'name': 'All', 'value': ''},
            {'name': 'Dropped', 'value': '1'},
            {'name': 'Not Dropped', 'value': '0'},
        ],
    },
    'min_user_rating': {
        'label': 'Min User Rating',
        'key': 'min_user_rating',
        'filter_key': 'min_user_rating',
        'icon': 'trending',
        'type': 'input',
    },
    'watched_status': {
        'label': 'TV show watched status',
        'key': 'watched_status',
        'filter_key': 'watched_status',
        'icon': 'settings',
        'type': 'select',
        'options': [
            {'name': 'All', 'value': ''},
            {'name': 'Unwatched', 'value': '0'},
            {'name': 'In Progress', 'value': '1'},
            {'name': 'Watched', 'value': '2'},
        ],
    },
    'air_date_gte': {
        'label': 'Episode Air Date >=',
        'key': 'air_date_gte',
        'filter_key': 'air_date_gte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'episode',
    },
    'air_date_lte': {
        'label': 'Episode Air Date <=',
        'key': 'air_date_lte',
        'filter_key': 'air_date_lte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'episode',
    },
    'first_air_date_gte': {
        'label': 'Show First Air Date >=',
        'key': 'first_air_date_gte',
        'filter_key': 'first_air_date_gte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'episode',
    },
    'first_air_date_lte': {
        'label': 'Show First Air Date <=',
        'key': 'first_air_date_lte',
        'filter_key': 'first_air_date_lte',
        'icon': 'discover',
        'type': 'date',
        'media_type': 'episode',
    },
    'episode_rating_gte': {
        'label': 'Min Episode Rating',
        'key': 'episode_rating_gte',
        'filter_key': 'episode_rating_gte',
        'icon': 'trending',
        'type': 'input',
        'media_type': 'episode',
    },
    'episode_rating_lte': {
        'label': 'Max Episode Rating',
        'key': 'episode_rating_lte',
        'filter_key': 'episode_rating_lte',
        'icon': 'trending',
        'type': 'input',
        'media_type': 'episode',
    },
    'episode_votes_gte': {
        'label': 'Min Episode Votes',
        'key': 'episode_votes_gte',
        'filter_key': 'episode_votes_gte',
        'icon': 'trending',
        'type': 'input',
        'media_type': 'episode',
    },
    'sort_by': {
        'label': 'Sort By',
        'key': 'sort_by',
        'filter_key': 'sort_by',
        'icon': 'lists',
        'type': 'select',
        'media_type': 'movie',
        'options': [
            {'name': 'Release Date (Newest)', 'value': 'release_date.desc'},
            {'name': 'Release Date (Oldest)', 'value': 'release_date.asc'},
            {'name': 'Rating (High to Low)', 'value': 'rating.desc'},
            {'name': 'Rating (Low to High)', 'value': 'rating.asc'},
            {'name': 'Title (A-Z)', 'value': 'title.asc'},
            {'name': 'Title (Z-A)', 'value': 'title.desc'},
            {'name': 'Random', 'value': 'random'},
        ],
    },
    'sort_by_tv': {
        'label': 'Sort By',
        'key': 'sort_by_tv',
        'filter_key': 'sort_by',
        'icon': 'lists',
        'type': 'select',
        'media_type': 'tvshow',
        'options': [
            {'name': 'Air Date (Newest)', 'value': 'first_air_date.desc'},
            {'name': 'Air Date (Oldest)', 'value': 'first_air_date.asc'},
            {'name': 'Rating (High to Low)', 'value': 'rating.desc'},
            {'name': 'Rating (Low to High)', 'value': 'rating.asc'},
            {'name': 'Title (A-Z)', 'value': 'title.asc'},
            {'name': 'Title (Z-A)', 'value': 'title.desc'},
            {'name': 'Random', 'value': 'random'},
        ],
    },
    'sort_by_ep': {
        'label': 'Sort By',
        'key': 'sort_by_ep',
        'filter_key': 'sort_by',
        'icon': 'lists',
        'type': 'select',
        'media_type': 'episode',
        'options': [
            {'name': 'Air Date (Newest)', 'value': 'air_date.desc'},
            {'name': 'Air Date (Oldest)', 'value': 'air_date.asc'},
            {'name': 'Title (A-Z)', 'value': 'title.asc'},
            {'name': 'Title (Z-A)', 'value': 'title.desc'},
            {'name': 'Random', 'value': 'random'},
        ],
    },
}

FILTER_LIST_ID = 2100
SAVE_BUTTON_ID = 10
EXIT_BUTTON_ID = 11
YEAR_KEYS = {'min_year', 'max_year', 'min_first_aired_year', 'max_first_aired_year'}
NEXT_EPISODES_LIST_ID = 'orac|next_episodes'
NEXT_EPISODES_LIST_NAME = 'Next Episodes'

_MEDIA_LABELS = {
    'movie': 'MOVIES',
    'tvshow': 'TV SHOWS',
    'episode': 'EPISODES',
}
_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_OFFSET_RE = re.compile(r'^[Tt]([+-])(\d{1,3})$')


def validate_date_filter(raw_value):
    """Validates YYYY-MM-DD or T+/-X (1..365 days); returns normalized string or None."""
    val = (raw_value or '').strip()
    if not val:
        return None
    if _DATE_RE.match(val):
        try:
            datetime.strptime(val, '%Y-%m-%d')
            return val
        except ValueError:
            return None
    match = _OFFSET_RE.match(val)
    if match:
        days = int(match.group(2))
        if 1 <= days <= 365:
            return val.upper()
    return None


class InternalIndexerDialog(BaseDialog):
    def __init__(self, xml_filename, media_type='movie', is_edit=False, index_name='', parameters=None):
        super().__init__(xml_filename)
        self.media_type = media_type or 'movie'
        self.is_edit = bool(is_edit)
        self.index_name = index_name or ''
        self.status_label = ''
        self._values = {}
        self._display = {}
        self.setProperty('media_type_label', _MEDIA_LABELS.get(self.media_type, f'{self.media_type.upper()}S'))
        self._init_attributes(parameters)

    def _matches_media_type(self, item_spec):
        allowed = item_spec.get('media_type')
        if not allowed:
            return True
        if isinstance(allowed, (list, tuple, set)):
            return self.media_type in allowed
        return allowed == self.media_type

    def _genres_for_media(self):
        return MOVIE_GENRES if self.media_type == 'movie' else TVSHOW_GENRES

    def _format_display_value(self, item_spec, raw_value):
        ftype = item_spec['type']
        if ftype == 'genre':
            genre_list = self._genres_for_media()
            ids = str(raw_value).split('|')
            return '|'.join(
                next((g['name'] for g in genre_list if str(g['id']) == gid), gid)
                for gid in ids
            )
        if ftype == 'multi_select':
            vals = str(raw_value).split('|')
            return '|'.join(
                next((opt['name'] for opt in item_spec['options'] if opt['value'] == v), v)
                for v in vals
            )
        if ftype == 'select':
            return next(
                (opt['name'] for opt in item_spec['options'] if opt['value'] == str(raw_value)),
                str(raw_value),
            )
        if ftype == 'list':
            parts = []
            for part in str(raw_value).split(','):
                token = part.strip()
                if not token:
                    continue
                if token.lower() == NEXT_EPISODES_LIST_ID:
                    parts.append(NEXT_EPISODES_LIST_NAME)
                else:
                    parts.append(token.split('|')[-1])
            return ', '.join(parts)
        return str(raw_value)

    def _init_attributes(self, parameters):
        for key in DISCOVER_ITEMS:
            self._values[key] = ''
            self._display[key] = ''

        if not self.is_edit or not parameters:
            self._update_status()
            return

        if isinstance(parameters, str):
            try:
                params = json.loads(parameters) or {}
            except (ValueError, TypeError):
                params = {}
        else:
            params = dict(parameters)

        for key, item_spec in DISCOVER_ITEMS.items():
            if not self._matches_media_type(item_spec):
                continue
            filter_key = item_spec.get('filter_key')
            if filter_key and filter_key in params and params[filter_key] not in (None, ''):
                raw_val = params[filter_key]
                # Legacy simple indexes could store genres as a list of names or pipe-separated IDs
                if isinstance(raw_val, list):
                    param_str = '|'.join(str(x) for x in raw_val)
                else:
                    param_str = str(raw_val)
                self._values[key] = param_str
                self._display[key] = self._format_display_value(item_spec, param_str)
        self._update_status()

    def onInit(self):
        self.make_menu()

    def run(self):
        self.doModal()
        self.clearProperties()

    def onAction(self, action):
        if action in self.closing_actions:
            self.close()

    def onClick(self, control_id):
        if control_id == FILTER_LIST_ID:
            self._handle_filter_selection()
        elif control_id in (SAVE_BUTTON_ID, EXIT_BUTTON_ID):
            self._handle_button(control_id)

    def _set_filter(self, key, raw_value, display_value, list_item=None):
        self._values[key] = raw_value
        self._display[key] = display_value
        if list_item is not None:
            list_item.setProperty('label2', display_value)

    def _handle_filter_selection(self):
        try:
            list_item = self.get_listitem(FILTER_LIST_ID)
            if not list_item:
                return
            key = list_item.getProperty('key')
            chosen = DISCOVER_ITEMS.get(key)
            if not chosen:
                return

            current_display = self._display.get(key, '')
            if current_display:
                should_clear = dialog_confirm(
                    'Internal Index',
                    'Clear current value?',
                    nolabel='Change',
                    yeslabel='Clear',
                )
                if should_clear:
                    self._set_filter(key, '', '', list_item)
                    if key in ('with_genres', 'without_genres'):
                        self.refresh_menu()
                    self._update_status()
                    return

            ftype = chosen['type']
            if ftype == 'genre':
                self._pick_genres(key, chosen, list_item)
            elif ftype == 'multi_select':
                self._pick_multi_select(key, chosen, list_item)
            elif ftype == 'select':
                self._pick_single_select(key, chosen, list_item)
            elif ftype == 'tag':
                self._pick_tags(key, chosen, list_item)
            elif ftype == 'date':
                self._pick_date(key, chosen, current_display, list_item)
            elif ftype == 'list':
                self._pick_lists(key, chosen, list_item)
            elif ftype == 'select_language':
                self._pick_language(key, chosen, list_item)
            else:
                self._pick_text_input(key, chosen, current_display, list_item)

            self._update_status()
        except Exception as exc:
            logger('InternalIndexer', f'Filter selection error: {exc}')

    def _pick_genres(self, key, chosen, list_item):
        genres = self._genres_for_media()
        current_ids = self._values[key].split('|') if self._values[key] else []
        preselect = [i for i, g in enumerate(genres) if str(g['id']) in current_ids]
        indices = dialog_multiselect(chosen['label'], [g['name'] for g in genres], preselect=preselect)
        if indices is None:
            return
        if not indices:
            self._set_filter(key, '', '', list_item)
            self.refresh_menu()
            return
        picked = [genres[i] for i in indices]
        ids_str = '|'.join(str(g['id']) for g in picked)
        names_str = '|'.join(g['name'] for g in picked)
        self._set_filter(key, ids_str, names_str, list_item)
        opposite_key = 'without_genres' if key == 'with_genres' else 'with_genres'
        self._set_filter(opposite_key, '', '')
        self.refresh_menu()

    def _pick_multi_select(self, key, chosen, list_item):
        options = chosen['options']
        current_vals = self._values[key].split('|') if self._values[key] else []
        preselect = [i for i, opt in enumerate(options) if opt['value'] in current_vals]
        indices = dialog_multiselect(chosen['label'], [opt['name'] for opt in options], preselect=preselect)
        if indices is None:
            return
        picked = [options[i] for i in indices]
        val_str = '|'.join(opt['value'] for opt in picked)
        disp_str = '|'.join(opt['name'] for opt in picked)
        self._set_filter(key, val_str, disp_str, list_item)

    def _pick_single_select(self, key, chosen, list_item):
        options = chosen['options']
        idx = dialog_select(chosen['label'], [opt['name'] for opt in options])
        if idx < 0:
            return
        opt = options[idx]
        self._set_filter(key, opt['value'], opt['name'] if opt['value'] else '', list_item)

    def _pick_tags(self, key, chosen, list_item):
        try:
            res = get_orac_client().get_all_tags() or {}
        except OracClientError as exc:
            dialog_ok('Internal Index', f'Failed to fetch tags: {exc}')
            return
        tags = res.get('tags', []) if isinstance(res, dict) and res.get('success') else []
        if not tags:
            dialog_ok('Internal Index', 'No tags found in database.')
            return
        current_vals = self._values[key].split('|') if self._values[key] else []
        preselect = [i for i, t in enumerate(tags) if t in current_vals]
        indices = dialog_multiselect(chosen['label'], tags, preselect=preselect)
        if indices is None:
            return
        val_str = '|'.join(tags[i] for i in indices)
        self._set_filter(key, val_str, val_str, list_item)

    def _pick_date(self, key, chosen, current_display, list_item):
        value = dialog_input(chosen['label'], default=current_display)
        if not value:
            return
        final_date = validate_date_filter(value)
        if not final_date:
            dialog_ok('Internal Index', 'Invalid format. Use YYYY-MM-DD or T+/-X (e.g., T-7, T+30 up to 365 days).')
            return
        self._set_filter(key, final_date, final_date, list_item)

    def _pick_lists(self, key, chosen, list_item):
        try:
            all_lists = get_orac_client().get_lists({
                'name': 'my_lists',
                'item_type': 'all',
                'exclude_empty': 'false',
            }) or []
        except OracClientError as exc:
            dialog_ok('Internal Index', f'Failed to fetch lists: {exc}')
            return
        dialog_list = []
        if self.media_type == 'episode':
            dialog_list.append({'name': NEXT_EPISODES_LIST_NAME, 'id': NEXT_EPISODES_LIST_ID})
        dialog_list.extend(
            {'name': item.get('name') or item.get('slug') or 'Unnamed', 'id': f"{item.get('user')}|{item.get('slug')}"}
            for item in all_lists
        )
        if not dialog_list:
            dialog_ok('Internal Index', 'No lists found.')
            return
        current_ids = self._values[key].split(',') if self._values[key] else []
        preselect = [i for i, item in enumerate(dialog_list) if item['id'] in current_ids]
        indices = dialog_multiselect(chosen['label'], [item['name'] for item in dialog_list], preselect=preselect)
        if indices is None:
            return
        picked = [dialog_list[i] for i in indices]
        ids_str = ','.join(item['id'] for item in picked)
        names_str = ', '.join(item['name'] for item in picked)
        self._set_filter(key, ids_str, names_str, list_item)

    def _pick_language(self, key, chosen, list_item):
        try:
            res = get_orac_client().get_available_languages() or {}
        except OracClientError as exc:
            dialog_ok('Internal Index', f'Failed to fetch languages: {exc}')
            return
        languages = res.get('languages', []) if isinstance(res, dict) and res.get('success') else []
        if not languages:
            dialog_ok('Internal Index', 'No languages found in database.')
            return
        idx = dialog_select(chosen['label'], [str(lang) for lang in languages])
        if idx < 0:
            return
        lang = str(languages[idx])
        self._set_filter(key, lang, lang, list_item)

    def _pick_text_input(self, key, chosen, current_display, list_item):
        value = dialog_input(chosen['label'], default=current_display).strip()
        if not value:
            return
        if key in YEAR_KEYS:
            max_year = datetime.now().year + 10
            if not value.isdigit() or len(value) != 4 or not (1800 <= int(value) <= max_year):
                dialog_ok('Internal Index', 'Invalid year. Please enter a valid 4-digit year (e.g., 2024).')
                return
        self._set_filter(key, value, value, list_item)

    def build_parameters(self):
        filter_dict = {}
        for key, item_spec in DISCOVER_ITEMS.items():
            if not self._matches_media_type(item_spec):
                continue
            val = self._values.get(key)
            if val:
                filter_dict[item_spec['filter_key']] = val
        return filter_dict

    def _handle_button(self, control_id):
        if control_id == EXIT_BUTTON_ID:
            self.close()
            return

        default_name = self.index_name if self.is_edit else self.status_label
        label = dialog_input('Index Name', default=default_name).strip()
        if not label:
            return

        payload = {
            'item_type': self.media_type,
            'label': label,
            'parameters': self.build_parameters(),
        }
        if self.is_edit and self.index_name:
            payload['original_label'] = self.index_name

        try:
            res = get_orac_client().add_internal_index(payload) or {}
            if res.get('status') == 'success' or res.get('success'):
                notification(f'Index "{label}" saved.')
            else:
                notification('Failed to save index.')
        except OracClientError as exc:
            logger('InternalIndexer', f'Save failed: {exc}')
            notification(f'Failed to save index: {exc}')

        self.close()
        self.sleep(300)
        container_refresh()

    def make_menu(self):
        with_genres_set = bool(self._display.get('with_genres'))
        without_genres_set = bool(self._display.get('without_genres'))
        items = []
        for key, item_spec in DISCOVER_ITEMS.items():
            if not self._matches_media_type(item_spec):
                continue
            if key == 'with_genres' and without_genres_set:
                continue
            if key == 'without_genres' and with_genres_set:
                continue
            listitem = self.make_listitem()
            listitem.setProperty('label1', item_spec['label'])
            listitem.setProperty('label2', self._display.get(key) or '')
            listitem.setProperty('icon', get_icon(item_spec['icon']))
            listitem.setProperty('key', key)
            items.append(listitem)
        self.add_items(FILTER_LIST_ID, items)
        self.set_focus_id(FILTER_LIST_ID)

    def refresh_menu(self):
        position = self.get_position(FILTER_LIST_ID)
        self.reset_control(FILTER_LIST_ID)
        self.make_menu()
        self.select_item(FILTER_LIST_ID, position)
        self.set_focus_id(FILTER_LIST_ID)

    def _update_status(self):
        active = any(bool(self._values.get(k)) for k in DISCOVER_ITEMS)
        self.setProperty('active_attributes', 'true' if active else 'false')
        if not active:
            self.status_label = ''
            self.setProperty('list_label', '')
            return

        parts = []
        for key, item_spec in DISCOVER_ITEMS.items():
            display = self._display.get(key)
            if not display:
                continue
            if key == 'with_genres':
                prefix = ''
            elif key == 'without_genres':
                prefix = 'exclude '
            else:
                prefix = f"{item_spec['label'].replace(' (mins)', '')}: "
            parts.append(f'{prefix}{display}')
        self.status_label = ' | '.join(parts)
        self.setProperty('list_label', self.status_label)


def open_internal_indexer_dialog(params):
    """Opens the filter-based Internal Indexer dialog."""
    dlg = InternalIndexerDialog(
        'orac_indexer.xml',
        media_type=params.get('item_type', 'movie'),
        is_edit=params.get('is_edit') == 'true',
        index_name=params.get('index_id', ''),
        parameters=params.get('parameters', '{}'),
    )
    dlg.run()
    del dlg
