# -*- coding: utf-8 -*-
import json
from core.kodi import (
    add_dir,
    add_items,
    build_url,
    container_refresh,
    dialog_confirm,
    end_directory,
    external,
    logger,
    notification,
    set_category,
    set_content,
    set_sort_method,
    set_view_mode,
)
from core.settings import nextep_include_unaired, nextep_include_watchlists
from orac.client import OracClientError, get_orac_client
from orac.infotagger import build_episode_item, build_movie_item, build_tvshow_item

RUN_PLUGIN = 'RunPlugin(%s)'


def internal(handle, params):
    item_type = params.get('item_type', 'movie')
    add_dir(handle, {'mode': 'indexer.internal_create', 'item_type': item_type}, '[B]+ Create New Index[/B]', icon='new', is_folder=False)

    try:
        resp = get_orac_client().get_internal_indexes({'item_type': item_type}) or {}
    except OracClientError as exc:
        logger('Indexer', f'Internal indexes error: {exc}')
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    indexes = resp.get('indexes', []) if resp.get('success') else []
    for idx in indexes:
        idx_id = idx.get('id', 'Unnamed Index')
        p_dict = idx.get('parameters', {})
        is_random = p_dict.get('sort_by') == 'random' or p_dict.get('sort_by_tv') == 'random'
        has_next_ep = 'orac|next_episodes' in [
            x.strip().lower() for x in str(p_dict.get('with_lists', '')).split(',') if x.strip()
        ]
        cm = [
            (
                '[B]Edit Index[/B]',
                RUN_PLUGIN % build_url({
                    'mode': 'indexer.internal_edit',
                    'index_id': idx_id,
                    'item_type': item_type,
                    'parameters': json.dumps(p_dict),
                }),
            ),
            (
                '[B]Delete Index[/B]',
                RUN_PLUGIN % build_url({'mode': 'indexer.internal_delete', 'index_id': idx_id, 'item_type': item_type}),
            ),
        ]
        add_dir(
            handle,
            {
                'mode': 'indexer.internal_view',
                'index_id': idx_id,
                'item_type': item_type,
                'is_random': 'true' if is_random else 'false',
                'no_cache': 'true' if (is_random or has_next_ep) else 'false',
            },
            idx_id,
            icon='lists',
            is_folder=True,
            cm_items=cm,
        )

    set_content(handle, 'files')
    set_category(handle, f'{item_type.title()} Indexes')
    set_sort_method(handle, 'none')
    end_directory(handle, cache_to_disc=False)
    set_view_mode('main', 'files')


def internal_create(handle, params):
    from windows.internal_indexer import open_internal_indexer_dialog
    open_internal_indexer_dialog({
        'item_type': params.get('item_type', 'movie'),
        'is_edit': 'false',
    })


def internal_edit(handle, params):
    from windows.internal_indexer import open_internal_indexer_dialog
    open_internal_indexer_dialog({
        'item_type': params.get('item_type', 'movie'),
        'is_edit': 'true',
        'index_id': params.get('index_id', ''),
        'parameters': params.get('parameters', '{}'),
    })


def internal_delete(handle, params):
    index_id = params.get('index_id')
    item_type = params.get('item_type', 'movie')
    if not index_id:
        return
    if not dialog_confirm('Delete Index', f'Delete index [B]{index_id}[/B]?'):
        return
    try:
        get_orac_client().delete_internal_index({'index_id': index_id, 'item_type': item_type})
        notification(f'Deleted {index_id}')
        container_refresh()
    except OracClientError as exc:
        notification(f'Delete failed: {exc}')


def internal_view(handle, params):
    index_id = params.get('index_id')
    item_type = params.get('item_type', 'movie')
    is_random = params.get('is_random') == 'true'
    if not index_id:
        end_directory(handle, cache_to_disc=False)
        return

    try:
        req = {'index_id': index_id, 'item_type': item_type}
        if item_type == 'episode':
            req['include_unaired'] = 'true' if nextep_include_unaired() else 'false'
            req['include_watchlists'] = 'true' if nextep_include_watchlists() else 'false'
        resp = get_orac_client().internal_index_contents(req) or {}
    except OracClientError as exc:
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    rows = resp.get('results', []) if resp.get('success') else []
    is_ext = external()
    kodi_items = []
    for raw in rows:
        if item_type == 'movie':
            built = build_movie_item(raw, is_external=is_ext)
        elif item_type == 'tvshow':
            built = build_tvshow_item(raw, is_external=is_ext)
        else:
            built = build_episode_item(raw, include_show_prefix=True)
        if built:
            kodi_items.append(built)

    add_items(handle, kodi_items)
    content = 'tvshows' if item_type == 'tvshow' else ('movies' if item_type == 'movie' else 'episodes')
    set_content(handle, content)
    set_category(handle, index_id)
    set_sort_method(handle, 'none')
    end_directory(handle, cache_to_disc=False)
    set_view_mode(f'view.{content}', content, is_ext)


def external_list(handle, params):
    media_type = params.get('media_type', 'movie')
    try:
        resp = get_orac_client().get_external_indexes({'media_type': media_type}) or {}
    except OracClientError as exc:
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    indexes = resp.get('indexes', []) if isinstance(resp, dict) else resp
    for idx in indexes:
        name = idx.get('id', 'Unnamed')
        is_random = '[random]' in json.dumps(idx.get('parameters', {}))
        cm = [(
            '[B]Delete Index[/B]',
            RUN_PLUGIN % build_url({'mode': 'indexer.external_delete', 'name': name, 'media_type': media_type}),
        )]
        add_dir(
            handle,
            {
                'mode': 'indexer.external_discover',
                'media_type': media_type,
                'name': name,
                'is_random': 'true' if is_random else 'false',
            },
            name,
            icon='discover',
            is_folder=True,
            cm_items=cm,
        )

    set_content(handle, 'files')
    set_category(handle, f'Discover ({media_type.title()})')
    end_directory(handle)
    set_view_mode('main', 'files')


def external_discover(handle, params):
    media_type = params.get('media_type', 'movie')
    name = params.get('name', '')
    is_random = params.get('is_random') == 'true'
    if not name:
        end_directory(handle, cache_to_disc=False)
        return

    try:
        client = get_orac_client()
        rows = (client.discover_tvshow({'name': name}) if media_type == 'tvshow' else client.discover_movie({'name': name})) or []
    except OracClientError as exc:
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    is_ext = external()
    kodi_items = []
    for raw in rows:
        built = build_tvshow_item(raw, is_external=is_ext) if media_type == 'tvshow' else build_movie_item(raw, is_external=is_ext)
        if built:
            kodi_items.append(built)

    add_items(handle, kodi_items)
    content = 'tvshows' if media_type == 'tvshow' else 'movies'
    set_content(handle, content)
    set_category(handle, name)
    set_sort_method(handle, 'none')
    end_directory(handle, cache_to_disc=not (is_ext or is_random))
    set_view_mode(f'view.{content}', content, is_ext)


def external_delete(handle, params):
    name = params.get('name')
    media_type = params.get('media_type', 'movie')
    if not name:
        return
    try:
        get_orac_client().delete_external_index({'id': name, 'media_type': media_type})
        notification(f'Removed {name}')
        container_refresh()
    except OracClientError as exc:
        notification(f'Failed to remove index: {exc}')
