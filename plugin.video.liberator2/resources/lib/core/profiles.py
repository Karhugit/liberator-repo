# -*- coding: utf-8 -*-
"""Read-only Orac Client Settings Profile sync for Liberator 2."""
import os
import time
from core.kodi import (
    ADDON_DATA,
    clear_property,
    container_refresh,
    dialog_select,
    get_property,
    load_json_file,
    logger,
    notification,
    save_json_file,
    set_property,
)
from core.settings import (
    PROFILE_MANAGED_KEYS,
    get_setting,
    orac_profile_enabled,
    orac_profile_name,
    set_setting,
)
from orac.client import OracClientError, OracNotConfiguredError, get_orac_client

PROFILE_SYNC_FILE = os.path.join(ADDON_DATA, 'profile_sync.json')
LOCAL_BACKUP_FILE = os.path.join(ADDON_DATA, 'local_settings_backup.json')
LOCAL_MENUS_BACKUP_FILE = os.path.join(ADDON_DATA, 'local_menus_backup.json')
MENUS_FILE = os.path.join(ADDON_DATA, 'menus.json')
PROFILE_APPLYING_PROP = 'liberator2.profile_applying'


def _to_kodi_str(val):
    if isinstance(val, bool):
        return 'true' if val else 'false'
    return str(val)


def _backup_local_settings_if_needed():
    if os.path.exists(LOCAL_BACKUP_FILE):
        return
    snapshot = {key: get_setting(key, '') for key in PROFILE_MANAGED_KEYS}
    save_json_file(LOCAL_BACKUP_FILE, snapshot)
    logger('Profiles', f'Backed up {len(snapshot)} local settings before enabling profile mode.')


def _backup_local_menus_if_needed():
    if os.path.exists(LOCAL_MENUS_BACKUP_FILE):
        return
    exists = os.path.exists(MENUS_FILE)
    data = load_json_file(MENUS_FILE, {}) if exists else {}
    if not isinstance(data, dict):
        data = {}
    save_json_file(LOCAL_MENUS_BACKUP_FILE, {'exists': exists, 'data': data})
    logger('Profiles', 'Backed up local menus before applying profile Main Menu.')


def _restore_local_menus():
    if not os.path.exists(LOCAL_MENUS_BACKUP_FILE):
        return False
    backup = load_json_file(LOCAL_MENUS_BACKUP_FILE, {})
    try:
        if isinstance(backup, dict) and backup.get('exists'):
            data = backup.get('data')
            if isinstance(data, dict):
                save_json_file(MENUS_FILE, data)
            elif os.path.exists(MENUS_FILE):
                os.remove(MENUS_FILE)
        else:
            if os.path.exists(MENUS_FILE):
                os.remove(MENUS_FILE)
    finally:
        try:
            os.remove(LOCAL_MENUS_BACKUP_FILE)
        except OSError:
            pass
    logger('Profiles', 'Restored local menus from backup.')
    return True


def is_menu_managed_by_profile():
    """Returns True when Main Menu is locked and managed by the active Orac profile."""
    if not orac_profile_enabled():
        return False
    state = load_json_file(PROFILE_SYNC_FILE, {})
    if not isinstance(state, dict) or not state.get('manage_menus'):
        return False
    active_name = orac_profile_name()
    synced_name = str(state.get('profile_name') or '')
    if active_name and synced_name and active_name.lower() != synced_name.lower():
        return False
    return True


def restore_local_settings():
    """Restores the user's backed-up local settings and menus when switching back to Local mode."""
    restored_menus = _restore_local_menus()
    if not os.path.exists(LOCAL_BACKUP_FILE):
        try:
            if os.path.exists(PROFILE_SYNC_FILE):
                os.remove(PROFILE_SYNC_FILE)
        except OSError:
            pass
        return restored_menus

    backup = load_json_file(LOCAL_BACKUP_FILE, {})
    restored = 0
    set_property(PROFILE_APPLYING_PROP, 'true')
    try:
        if isinstance(backup, dict):
            for key in PROFILE_MANAGED_KEYS:
                if key not in backup:
                    continue
                val_str = str(backup[key])
                if val_str != '' and get_setting(key, '') != val_str:
                    set_setting(key, val_str)
                    restored += 1
        for path in (LOCAL_BACKUP_FILE, PROFILE_SYNC_FILE):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass
    finally:
        clear_property(PROFILE_APPLYING_PROP)

    logger('Profiles', f'Restored {restored} local setting(s) from backup.')
    return True


def apply_profile_settings(profile_name, settings_dict, revision, manage_menus=False, menu_items=None):
    """Applies Orac profile settings (and optional Main Menu) read-only to Kodi."""
    if not isinstance(settings_dict, dict):
        return 0

    _backup_local_settings_if_needed()

    updated = 0
    menu_managed = bool(manage_menus) and isinstance(menu_items, list) and len(menu_items) > 0
    set_property(PROFILE_APPLYING_PROP, 'true')
    try:
        for key in PROFILE_MANAGED_KEYS:
            if key not in settings_dict:
                continue
            target_val = _to_kodi_str(settings_dict[key])
            if get_setting(key, '') != target_val:
                set_setting(key, target_val)
                updated += 1

        if menu_managed:
            _backup_local_menus_if_needed()
            menus_data = load_json_file(MENUS_FILE, {})
            if not isinstance(menus_data, dict):
                menus_data = {}
            menus_data['RootList'] = menu_items
            save_json_file(MENUS_FILE, menus_data)
        else:
            _restore_local_menus()

        save_json_file(PROFILE_SYNC_FILE, {
            'profile_name': profile_name,
            'revision': int(revision or 1),
            'manage_menus': menu_managed,
            'synced_at': time.time(),
        })
    finally:
        clear_property(PROFILE_APPLYING_PROP)

    logger('Profiles', f'Applied Orac profile "{profile_name}" (rev #{revision}, {updated} changed, manage_menus={menu_managed}).')
    return updated


def sync_active_profile(force=False, notify=False):
    """Checks Orac for updates to the active profile and applies them locally."""
    if not orac_profile_enabled():
        if notify:
            notification('Using local settings (Orac profile disabled).')
        return {'synced': False, 'reason': 'disabled'}

    active_name = orac_profile_name()
    if not active_name:
        if notify:
            notification('No Orac profile selected.')
        return {'synced': False, 'reason': 'no_profile'}

    since_rev = None
    if not force:
        state = load_json_file(PROFILE_SYNC_FILE, {})
        if isinstance(state, dict) and state.get('profile_name') == active_name and state.get('revision'):
            since_rev = state.get('revision')

    try:
        resp = get_orac_client().get_client_profile(active_name, since_rev=since_rev) or {}
    except (OracClientError, OracNotConfiguredError) as exc:
        logger('Profiles', f'Profile sync failed for "{active_name}": {exc}')
        if notify:
            notification(f'Profile sync failed: {exc}')
        return {'synced': False, 'error': str(exc)}

    if resp.get('changed') is False:
        rev = resp.get('revision', since_rev)
        if notify:
            notification(f'Profile "{active_name}" is up to date (rev #{rev}).')
        return {'synced': True, 'changed': False, 'revision': rev}

    profile = resp.get('profile')
    if not profile:
        if notify:
            notification(f'Orac profile "{active_name}" not found.')
        return {'synced': False, 'reason': 'not_found'}

    canonical_name = profile.get('name') or active_name
    rev = int(profile.get('revision') or 1)
    if canonical_name != active_name:
        set_property(PROFILE_APPLYING_PROP, 'true')
        try:
            set_setting('orac_profile.name', canonical_name)
        finally:
            clear_property(PROFILE_APPLYING_PROP)

    updated = apply_profile_settings(
        canonical_name,
        profile.get('settings') or {},
        rev,
        manage_menus=bool(profile.get('manage_menus', False)),
        menu_items=profile.get('menu_items'),
    )
    if notify:
        notification(f'Synced profile "{canonical_name}" (rev #{rev}, {updated} updated).')
    return {'synced': True, 'changed': True, 'revision': rev, 'updated': updated}


def select_profile(handle=None, params=None):
    """Fetches available profiles from Orac and lets the user pick one."""
    try:
        resp = get_orac_client().get_client_profiles() or {}
    except (OracClientError, OracNotConfiguredError) as exc:
        logger('Profiles', f'Failed to fetch profile list: {exc}')
        notification(f'Could not fetch profiles from Orac: {exc}')
        return False

    profiles = resp.get('profiles') or []
    if not profiles:
        notification('No client profiles found on Orac.')
        return False

    labels = []
    for prof in profiles:
        pname = prof.get('name', 'Unnamed')
        rev = prof.get('revision', 1)
        desc = (prof.get('description') or '').strip()
        suffix = f' — {desc}' if desc else ''
        labels.append(f'{pname}  [COLOR grey](rev #{rev}){suffix}[/COLOR]')

    choice = dialog_select('Select Orac Settings Profile', labels)
    if choice < 0:
        return False

    chosen_name = profiles[choice].get('name', '')
    if not chosen_name:
        return False

    set_property(PROFILE_APPLYING_PROP, 'true')
    try:
        set_setting('orac_profile.name', chosen_name)
        set_setting('orac_profile.enabled', 'true')
    finally:
        clear_property(PROFILE_APPLYING_PROP)

    result = sync_active_profile(force=True, notify=True)
    if result.get('synced'):
        container_refresh()
    return True


def sync_now(handle=None, params=None):
    """Forces an immediate one-way sync from Orac for the active profile."""
    result = sync_active_profile(force=True, notify=True)
    if result.get('changed'):
        container_refresh()
    return result
