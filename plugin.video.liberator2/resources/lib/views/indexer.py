# -*- coding: utf-8 -*-
import json
import random
from core.kodi import (
    NEXTPAGE_ICON,
    add_dir,
    add_items,
    build_url,
    container_refresh,
    dialog_confirm,
    end_directory,
    external,
    logger,
    make_dir_item,
    notification,
    set_category,
    set_content,
    set_sort_method,
    set_view_mode,
)
from core.settings import nextep_include_unaired, nextep_include_watchlists, widget_hide_next_page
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
    add_dir(
        handle,
        {'mode': 'indexer.external_create', 'media_type': media_type},
        '[B]+ Create New Index[/B]',
        icon='new',
        is_folder=False,
    )

    try:
        resp = get_orac_client().get_external_indexes({'item_type': media_type}) or {}
    except OracClientError as exc:
        logger('Indexer', f'External indexes error: {exc}')
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    indexes = resp.get('indexes', []) if isinstance(resp, dict) else resp
    for idx in indexes:
        name = idx.get('id', 'Unnamed')
        p_dict = idx.get('parameters') or {}
        if isinstance(p_dict, str):
            try:
                p_dict = json.loads(p_dict) or {}
            except (ValueError, TypeError):
                p_dict = {}
        stored_media_type = idx.get('media_type') or media_type
        is_random = p_dict.get('sort_by') == 'random' or '[random]' in json.dumps(p_dict)
        edit_params = {
            'mode': 'indexer.external_edit',
            'media_type': media_type,
            'stored_media_type': stored_media_type,
            'index_name': name,
            'parameters': json.dumps(p_dict),
        }
        if idx.get('add_to_library'):
            edit_params['add_to_library'] = 'true'
        cm = [
            ('[B]Edit Index[/B]', RUN_PLUGIN % build_url(edit_params)),
            (
                '[B]Delete Index[/B]',
                RUN_PLUGIN % build_url({'mode': 'indexer.external_delete', 'name': name, 'media_type': stored_media_type}),
            ),
        ]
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
    category_label = 'External TV Show Indexes' if media_type in ('tv', 'tvshow', 'show') else 'External Movie Indexes'
    set_category(handle, category_label)
    set_sort_method(handle, 'none')
    end_directory(handle, cache_to_disc=False)
    set_view_mode('main', 'files')


def external_create(handle, params):
    from windows.external_indexer import open_external_indexer_dialog
    open_external_indexer_dialog({
        'media_type': params.get('media_type', 'movie'),
        'is_edit': 'false',
    })


def external_edit(handle, params):
    from windows.external_indexer import open_external_indexer_dialog
    open_external_indexer_dialog({
        'media_type': params.get('media_type', 'movie'),
        'stored_media_type': params.get('stored_media_type', params.get('media_type', 'movie')),
        'is_edit': 'true',
        'index_name': params.get('index_name', ''),
        'parameters': params.get('parameters', '{}'),
        'add_to_library': params.get('add_to_library', ''),
    })


def external_discover(handle, params):
    media_type = params.get('media_type', 'movie')
    name = params.get('name', '')
    is_random = params.get('is_random') == 'true'
    try:
        page = max(1, int(params.get('page', 1) or 1))
    except (TypeError, ValueError):
        page = 1
    if not name:
        end_directory(handle, cache_to_disc=False)
        return

    try:
        client = get_orac_client()
        req = {'name': name, 'page': page, 'limit': 300, 'paginated': 'true'}
        resp = (client.discover_tvshow(req) if media_type == 'tvshow' else client.discover_movie(req)) or []
    except OracClientError as exc:
        notification(str(exc))
        end_directory(handle, cache_to_disc=False)
        return

    if isinstance(resp, dict):
        rows = resp.get('results') or []
        has_next = bool(resp.get('has_next'))
        try:
            total_pages = int(resp.get('total_pages') or page)
        except (TypeError, ValueError):
            total_pages = page
    else:
        rows = resp if isinstance(resp, list) else []
        has_next = False
        total_pages = page

    if is_random and isinstance(rows, list) and len(rows) > 1:
        random.shuffle(rows)

    is_ext = external()
    kodi_items = []
    for raw in rows:
        built = build_tvshow_item(raw, is_external=is_ext) if media_type == 'tvshow' else build_movie_item(raw, is_external=is_ext)
        if built:
            kodi_items.append(built)

    if has_next and not (is_ext and widget_hide_next_page()):
        next_page = page + 1
        label = f'Next Page ({next_page} of {total_pages}) >>' if total_pages > page else f'Next Page ({next_page}) >>'
        kodi_items.append(make_dir_item(
            {
                'mode': 'indexer.external_discover',
                'media_type': media_type,
                'name': name,
                'is_random': 'true' if is_random else 'false',
                'page': str(next_page),
            },
            label,
            icon=NEXTPAGE_ICON,
            is_folder=True,
        ))

    add_items(handle, kodi_items)
    content = 'tvshows' if media_type == 'tvshow' else 'movies'
    set_content(handle, content)
    set_category(handle, f'{name} (Page {page})' if page > 1 else name)
    set_sort_method(handle, 'none')
    end_directory(handle, cache_to_disc=False)
    set_view_mode(f'view.{content}', content, is_ext)


def external_delete(handle, params):
    name = params.get('name')
    media_type = params.get('media_type', 'movie')
    if not name:
        return
    if not dialog_confirm('Delete Index', f'Delete external index [B]{name}[/B]?'):
        return
    try:
        get_orac_client().delete_external_index({'index_id': name, 'item_type': media_type})
        notification(f'Removed {name}')
        container_refresh()
    except OracClientError as exc:
        notification(f'Failed to remove index: {exc}')
