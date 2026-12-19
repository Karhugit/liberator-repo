# -*- coding: utf-8 -*-
import io
import os
import subprocess
import sys
import requests
import xbmcvfs
from core.kodi import (
    ADDON,
    ADDON_NAME,
    dialog_confirm,
    dialog_ok,
    dialog_select,
    hide_busy_dialog,
    logger,
    show_busy_dialog,
)
from windows.textviewer import TextViewer

PASTE_URL = 'https://paste.kodi.tv/'
MAX_UPLOAD_BYTES = 950 * 1024
ERROR_FILTER_KEYWORDS = ('exception', 'error', '[test]')


def _colorize_line(line):
    line_content = line.strip()
    line_lower = line_content.lower()
    if any(token in line_lower for token in ('error:', 'error <', 'fatal:', 'fatal <', 'exception')):
        return f'[COLOR red]{line_content}[/COLOR]\n'
    if any(token in line_lower for token in ('warning:', 'warning <')):
        return f'[COLOR orange]{line_content}[/COLOR]\n'
    if any(token in line_lower for token in ('notice:', 'notice <')):
        return f'[COLOR blue]{line_content}[/COLOR]\n'
    if any(token in line_lower for token in ('debug:', 'debug <')):
        return f'[COLOR grey]{line_content}[/COLOR]\n'
    return line


def _resolve_path(path):
    if path and str(path).startswith('special://'):
        return xbmcvfs.translatePath(path)
    return path


def _read_text_file(path):
    resolved = _resolve_path(path)
    if resolved and os.path.exists(resolved):
        with open(resolved, 'r', encoding='utf-8', errors='replace') as fh:
            return fh.read()
    if not resolved or not xbmcvfs.exists(resolved):
        raise FileNotFoundError(resolved or path)
    vfs_file = xbmcvfs.File(resolved, 'r')
    try:
        raw = vfs_file.read()
    finally:
        vfs_file.close()
    if isinstance(raw, (bytes, bytearray)):
        return raw.decode('utf-8', errors='replace')
    return str(raw)


def copy_to_clipboard(text):
    data = str(text or '').encode('utf-8')
    try:
        if sys.platform == 'win32':
            subprocess.run(['clip'], input=data, check=True, creationflags=0x08000000)
            return True
        if sys.platform == 'darwin':
            subprocess.run(['pbcopy'], input=data, check=True)
            return True
        if sys.platform.startswith('linux'):
            for cmd in (['xclip', '-selection', 'clipboard'], ['xsel', '-bi']):
                try:
                    subprocess.run(cmd, input=data, check=True)
                    return True
                except OSError:
                    continue
    except Exception:
        return False
    return False


def show_text(heading, text=None, file_path=None, font_size='small', kodi_log=False):
    heading = str(heading or '').replace('[B]', '').replace('[/B]', '')
    filter_log = False
    if kodi_log:
        choice = dialog_select(heading, ['Full Log', 'Errors Only'])
        if choice < 0:
            return
        filter_log = (choice == 1)

    content = ''
    if file_path:
        show_busy_dialog()
        read_error = None
        try:
            raw_content = _read_text_file(file_path)
            if not filter_log and not kodi_log:
                content = raw_content
            else:
                lines_iter = io.StringIO(raw_content)
                if filter_log:
                    lines_iter = (
                        line for line in lines_iter
                        if any(kw in line.lower() for kw in ERROR_FILTER_KEYWORDS)
                    )
                if kodi_log:
                    content = ''.join(_colorize_line(line) for line in lines_iter)
                else:
                    content = ''.join(lines_iter)
        except Exception as exc:
            read_error = exc
        finally:
            hide_busy_dialog()

        if read_error is not None:
            logger('LogUtils', f'Error reading file {file_path}: {read_error}')
            dialog_ok(heading, f'Failed to read file:\n{read_error}')
            return
    elif isinstance(text, list):
        lines_iter = iter(text)
        if filter_log:
            lines_iter = (
                line for line in lines_iter
                if any(kw in line.lower() for kw in ERROR_FILTER_KEYWORDS)
            )
        if kodi_log:
            content = ''.join(_colorize_line(line) for line in lines_iter)
        else:
            content = ''.join(lines_iter)
    else:
        content = text or ''

    if filter_log and not content.strip():
        content = 'No errors or exceptions found in log.'

    TextViewer('textviewer.xml', heading=heading, text=content, font_size=font_size).run()


def view_text(handle, params):
    show_text(
        heading=params.get('heading') or 'Text Viewer',
        text=params.get('text'),
        file_path=params.get('file'),
        font_size=params.get('font_size', 'small'),
        kodi_log=params.get('kodi_log') == 'true',
    )


def view_kodi_log(handle, params):
    if params.get('old') == 'true':
        heading = 'Kodi Log Viewer (Old)'
        log_path = 'special://logpath/kodi.old.log'
    else:
        heading = 'Kodi Log Viewer'
        log_path = 'special://logpath/kodi.log'
    show_text(heading, file_path=log_path, font_size='small', kodi_log=True)


def upload_logfile(handle, params):
    log_files = [('Current Kodi Log', 'kodi.log'), ('Previous Kodi Log', 'kodi.old.log')]
    options = [f'{label} ({fname})' for label, fname in log_files]
    choice = dialog_select('Choose Which Log File to Upload', options)
    if choice < 0:
        return

    log_name, log_filename = log_files[choice]
    if not dialog_confirm(log_name, f'Upload {log_filename} to paste.kodi.tv?'):
        return

    log_path = _resolve_path(f'special://logpath/{log_filename}')
    result_heading = ''
    result_message = ''

    show_busy_dialog()
    try:
        try:
            content = _read_text_file(log_path)
        except (FileNotFoundError, OSError) as exc:
            logger('LogUtils', f'Could not read {log_filename}: {exc}')
            result_heading = 'Log Upload Failed'
            result_message = f'Could not read {log_filename}:\n{exc}'
        else:
            payload = content.encode('utf-8', errors='replace')
            if len(payload) > MAX_UPLOAD_BYTES:
                notice = b'[Log truncated to last ~950 KB for paste.kodi.tv]\n'
                tail = payload[-(MAX_UPLOAD_BYTES - len(notice)):]
                nl_idx = tail.find(b'\n')
                if nl_idx != -1:
                    tail = tail[nl_idx + 1:]
                payload = notice + tail

            user_agent = f'{ADDON_NAME} {ADDON.getAddonInfo("version")}'
            resp = requests.post(
                f'{PASTE_URL}documents',
                data=payload,
                headers={'User-Agent': user_agent},
                timeout=30,
            )
            try:
                data = resp.json() if resp.content else {}
            except ValueError:
                data = {}
            key = data.get('key') if isinstance(data, dict) else None
            if key:
                paste_url = f'{PASTE_URL}{key}'
                copied = copy_to_clipboard(paste_url)
                logger('LogUtils', f'Uploaded {log_filename} to {paste_url}')
                result_heading = 'Kodi Log Uploaded'
                result_message = f'{paste_url}\n\n(URL copied to clipboard)' if copied else paste_url
            else:
                detail = (data.get('message') if isinstance(data, dict) else None) or f'HTTP {resp.status_code}'
                logger('LogUtils', f'Upload failed for {log_filename}: {detail}')
                result_heading = 'Log Upload Failed'
                result_message = f'Could not upload log file:\n{detail}'
    except Exception as exc:
        logger('LogUtils', f'Upload failed for {log_filename}: {exc}')
        result_heading = 'Log Upload Failed'
        result_message = f'Could not upload log file:\n{exc}'
    finally:
        hide_busy_dialog()

    dialog_ok(result_heading, result_message)
