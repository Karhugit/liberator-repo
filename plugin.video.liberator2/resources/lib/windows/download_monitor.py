# -*- coding: utf-8 -*-
"""Live-polling Orac Download Monitor dialog for Liberator 2."""
import threading
import time
import xbmc

from core.kodi import dialog_confirm, dialog_select, logger, notification
from orac.client import OracClientError, get_orac_client
from windows.base import BaseDialog

LIST_ID = 2000
BTN_REFRESH = 10
BTN_CLEAR = 11
BTN_PREFETCH = 12
BTN_CLOSE = 13

ACTIVE_STATUSES = ('queued', 'resolving', 'cloud_pending', 'downloading')
ACTIVE_POLL_SECONDS = 2.0
IDLE_POLL_SECONDS = 8.0

_STATUS_META = {
    'downloading': ('Downloading', 'FF38BDF8'),
    'resolving': ('Resolving', 'FF60A5FA'),
    'cloud_pending': ('Cloud Caching', 'FFFBBF24'),
    'queued': ('Queued', 'FFCBD5E1'),
    'paused': ('Paused', 'FFFB923C'),
    'completed': ('Completed', 'FF4ADE80'),
    'failed': ('Failed', 'FFF87171'),
    'cancelled': ('Cancelled', 'FF94A3B8'),
}


def _format_bytes(num_bytes):
    try:
        val = float(num_bytes or 0)
    except (TypeError, ValueError):
        return '0 B'
    if val <= 0:
        return '0 B'
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if val < 1024.0 or unit == 'TB':
            if unit == 'B':
                return f'{int(val)} B'
            return f'{val:.2f} {unit}' if unit in ('GB', 'TB') else f'{val:.1f} {unit}'
        val /= 1024.0
    return f'{val:.2f} TB'


def _format_speed(bps):
    try:
        val = float(bps or 0)
    except (TypeError, ValueError):
        return '0 B/s'
    if val <= 0:
        return '0 B/s'
    return f'{_format_bytes(val)}/s'


def _format_eta(seconds):
    if seconds is None:
        return '--'
    try:
        sec = int(seconds)
    except (TypeError, ValueError):
        return '--'
    if sec < 0:
        return '--'
    if sec >= 3600:
        hours = sec // 3600
        minutes = (sec % 3600) // 60
        return f'{hours}h {minutes:02d}m'
    minutes = sec // 60
    rem = sec % 60
    return f'{minutes:02d}:{rem:02d}'


def _build_progress_bar(pct, color='FF38BDF8', width=18):
    try:
        clamped = max(0.0, min(100.0, float(pct or 0.0)))
    except (TypeError, ValueError):
        clamped = 0.0
    filled = int(round((clamped / 100.0) * width))
    empty = max(0, width - filled)
    return f'[COLOR {color}]{"█" * filled}[/COLOR][COLOR FF555555]{"░" * empty}[/COLOR]'


def _format_job_props(job):
    status = str(job.get('status') or 'queued').lower()
    status_label, status_color = _STATUS_META.get(status, (status.title(), 'FFCBD5E1'))

    title = str(job.get('title') or job.get('release_name') or 'Untitled')
    media_type = str(job.get('media_type') or '').lower()
    if media_type != 'movie' and job.get('season') is not None and job.get('episode') is not None:
        try:
            title = f'{title}  S{int(job["season"]):02d}E{int(job["episode"]):02d}'
        except (TypeError, ValueError):
            pass
    elif job.get('year'):
        title = f'{title} ({job.get("year")})'

    tags = []
    if job.get('auto_prefetch'):
        tags.append('[PREFETCH]')
    if job.get('provider'):
        tags.append(str(job['provider']))
    if job.get('quality'):
        tags.append(str(job['quality']))
    title_line = f'{title}  •  {" | ".join(tags)}' if tags else title

    try:
        pct = float(job.get('progress') or 0.0)
    except (TypeError, ValueError):
        pct = 0.0
    if status == 'completed':
        pct = 100.0

    bar_color = 'FF4ADE80' if status == 'completed' else (
        'FFFBBF24' if status == 'cloud_pending' else (
            'FFF87171' if status == 'failed' else 'FF38BDF8'
        )
    )
    bar = _build_progress_bar(pct, color=bar_color)

    done_bytes = job.get('downloaded_bytes') or 0
    total_bytes = job.get('total_bytes') or 0
    if status == 'cloud_pending':
        progress_line = f'{bar}  {pct:.1f}%   Caching to debrid cloud...'
    elif total_bytes and int(total_bytes) > 0:
        progress_line = f'{bar}  {pct:.1f}%   {_format_bytes(done_bytes)} / {_format_bytes(total_bytes)}'
    elif done_bytes and int(done_bytes) > 0:
        progress_line = f'{bar}  {pct:.1f}%   {_format_bytes(done_bytes)}'
    else:
        progress_line = f'{bar}  {pct:.1f}%'

    err_text = str(job.get('error') or '').strip()
    if status == 'downloading':
        speed_line = f'{_format_speed(job.get("speed_bps"))}   •   ETA {_format_eta(job.get("eta_seconds"))}'
    elif status == 'failed' and err_text:
        speed_line = f'[COLOR FFF87171]{err_text[:60]}[/COLOR]'
    elif status == 'completed':
        speed_line = 'Ready for local playback'
    elif status == 'paused':
        speed_line = 'Paused — press OK to resume'
    elif status == 'queued':
        speed_line = 'Waiting in queue'
    elif status == 'resolving':
        speed_line = 'Resolving stream link...'
    elif status == 'cloud_pending':
        speed_line = f'Cloud {pct:.1f}%'
    else:
        speed_line = ''

    release_name = str(job.get('release_name') or '').strip()
    dest_dir = str(job.get('dest_dir') or '').strip()
    dest_path = str(job.get('dest_path') or '').strip()
    detail_parts = []
    if release_name:
        detail_parts.append(release_name)
    if dest_dir and not dest_path:
        detail_parts.append(f'Dest: {dest_dir}')
    detail_line1 = '  •  '.join(detail_parts) if detail_parts else title
    detail_line2 = f'Error: {err_text}' if err_text else (dest_path or dest_dir or '')

    return {
        'job_id': str(job.get('id') or ''),
        'title_line': title_line,
        'status_label': status_label,
        'status_color': status_color,
        'progress_line': progress_line,
        'speed_line': speed_line,
        'detail_line1': detail_line1,
        'detail_line2': detail_line2,
        'raw_status': status,
        'dest_path': dest_path,
    }


class DownloadMonitor(BaseDialog):
    """Modal Kodi dialog showing live Orac download progress with adaptive polling."""

    def __init__(self, xml_filename):
        super().__init__(xml_filename)
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._lock = threading.Lock()
        self._menu_open = False
        self._has_active = False
        self._row_ids = []
        self._row_items = {}
        self._jobs_by_id = {}
        self._poll_thread = None

    def onInit(self):
        self.setProperty('has_items', 'false')
        self.setProperty('empty_message', 'Loading downloads...')
        self.setProperty('summary_line', 'Connecting to Orac...')
        self.setProperty('conn_status', 'Connecting...')
        self.refresh_once()
        self.set_focus_id(LIST_ID if self._row_ids else BTN_REFRESH)
        if self._poll_thread is None or not self._poll_thread.is_alive():
            self._stop_event.clear()
            self._poll_thread = threading.Thread(
                target=self._poll_loop,
                name='LiberatorDownloadMonitorPoll',
                daemon=True,
            )
            self._poll_thread.start()

    def _shutdown(self):
        self._stop_event.set()
        self._wake_event.set()
        if self._poll_thread is not None and self._poll_thread.is_alive():
            if threading.current_thread() is not self._poll_thread:
                self._poll_thread.join(timeout=2.0)

    def _poll_loop(self):
        monitor = xbmc.Monitor()
        while not self._stop_event.is_set() and not monitor.abortRequested():
            interval = ACTIVE_POLL_SECONDS if self._has_active else IDLE_POLL_SECONDS
            self._wake_event.wait(interval)
            self._wake_event.clear()
            if self._stop_event.is_set() or monitor.abortRequested():
                break
            if self._menu_open:
                continue
            self.refresh_once()

    def refresh_once(self):
        try:
            resp = get_orac_client().get_downloads(timeout=5) or {}
            downloads = resp.get('downloads') if isinstance(resp, dict) else []
            if not isinstance(downloads, list):
                downloads = []
            self._apply_snapshot(downloads)
        except OracClientError as exc:
            logger('DownloadMonitor', f'Poll failed: {exc}')
            self.setProperty('conn_status', f'Connection error • {time.strftime("%H:%M:%S")}')
            if not self._row_ids:
                self.setProperty('empty_message', f'Unable to reach Orac: {exc}')
        except Exception as exc:
            logger('DownloadMonitor', f'Unexpected refresh error: {exc}')

    def _apply_snapshot(self, downloads):
        with self._lock:
            active_count = 0
            queued_count = 0
            completed_count = 0
            total_speed = 0.0
            for job in downloads:
                st = str(job.get('status') or '').lower()
                if st in ('downloading', 'resolving', 'cloud_pending'):
                    active_count += 1
                elif st == 'queued':
                    queued_count += 1
                elif st == 'completed':
                    completed_count += 1
                if st == 'downloading':
                    try:
                        total_speed += float(job.get('speed_bps') or 0.0)
                    except (TypeError, ValueError):
                        pass

            self._has_active = any(str(j.get('status') or '').lower() in ACTIVE_STATUSES for j in downloads)
            summary = f'Active: {active_count}   |   Queued: {queued_count}   |   Completed: {completed_count}'
            if total_speed > 0:
                summary = f'{summary}   |   {_format_speed(total_speed)}'
            self.setProperty('summary_line', summary)

            mode_label = 'Live' if self._has_active else 'Idle'
            self.setProperty('conn_status', f'{mode_label} • Updated {time.strftime("%H:%M:%S")}')
            self.setProperty('has_items', 'true' if downloads else 'false')
            if not downloads:
                self.setProperty('empty_message', 'No downloads in queue.')

            self._jobs_by_id = {str(j.get('id') or ''): j for j in downloads}
            new_ids = [str(j.get('id') or '') for j in downloads]

            if new_ids == self._row_ids:
                for job in downloads:
                    jid = str(job.get('id') or '')
                    li = self._row_items.get(jid)
                    if li is not None:
                        props = _format_job_props(job)
                        li.setLabel(props['title_line'])
                        li.setProperties(props)
                return

            prev_selected_id = None
            prev_pos = self.get_position(LIST_ID)
            if 0 <= prev_pos < len(self._row_ids):
                prev_selected_id = self._row_ids[prev_pos]

            self.reset_control(LIST_ID)
            items = []
            new_item_map = {}
            for job in downloads:
                jid = str(job.get('id') or '')
                props = _format_job_props(job)
                li = self.make_listitem()
                li.setLabel(props['title_line'])
                li.setProperties(props)
                items.append(li)
                new_item_map[jid] = li

            self._row_ids = new_ids
            self._row_items = new_item_map

            if items:
                self.add_items(LIST_ID, items)
                if prev_selected_id in new_ids:
                    self.select_item(LIST_ID, new_ids.index(prev_selected_id))
                elif 0 <= prev_pos < len(new_ids):
                    self.select_item(LIST_ID, prev_pos)
                else:
                    self.select_item(LIST_ID, 0)
            else:
                self.set_focus_id(BTN_REFRESH)

    def _trigger_immediate_refresh(self):
        self.refresh_once()
        self._wake_event.set()

    def _handle_clear(self):
        try:
            res = get_orac_client().clear_downloads() or {}
            removed = res.get('removed', 0)
            notification(f'Cleared {removed} finished download(s)')
        except OracClientError as exc:
            notification(f'Clear failed: {exc}')
        self._trigger_immediate_refresh()

    def _handle_run_prefetch(self):
        try:
            res = get_orac_client().run_prefetch() or {}
            if res.get('started') is False:
                notification(res.get('message') or 'Prefetch sweep already running')
            else:
                notification('Prefetch sweep started on Orac')
        except OracClientError as exc:
            notification(f'Prefetch failed: {exc}')
        self._trigger_immediate_refresh()

    def _open_job_actions(self):
        li = self.get_listitem(LIST_ID)
        if not li:
            return
        job_id = li.getProperty('job_id')
        if not job_id:
            return
        with self._lock:
            job = dict(self._jobs_by_id.get(job_id) or {})
        status = str(job.get('status') or li.getProperty('raw_status') or '').lower()

        if status in ('downloading', 'resolving', 'cloud_pending', 'queued'):
            options = ['Pause Download', 'Cancel Download']
        elif status == 'paused':
            options = ['Resume Download', 'Cancel Download']
        elif status in ('failed', 'cancelled'):
            options = ['Retry Download', 'Remove from Queue']
        elif status == 'completed':
            options = ['Remove from Queue', 'Delete Local File & Remove']
        else:
            options = ['Remove from Queue']

        self._menu_open = True
        try:
            heading = str(job.get('title') or li.getProperty('title_line') or 'Download Options')
            choice_idx = dialog_select(heading, options)
            if choice_idx < 0:
                return
            choice = options[choice_idx]
            client = get_orac_client()

            if choice == 'Pause Download':
                client.pause_download(job_id)
                notification('Download paused')
            elif choice == 'Resume Download':
                client.resume_download(job_id)
                notification('Download resumed')
            elif choice == 'Cancel Download':
                client.cancel_download(job_id)
                notification('Download cancelled')
            elif choice == 'Retry Download':
                client.retry_download(job_id)
                notification('Download queued for retry')
            elif choice == 'Remove from Queue':
                client.delete_download(job_id, delete_file=False)
                notification('Removed from download queue')
            elif choice == 'Delete Local File & Remove':
                if not dialog_confirm(
                    'Delete Download',
                    f'Permanently delete local file for [B]{heading}[/B]?',
                ):
                    return
                client.delete_download(job_id, delete_file=True)
                notification('Deleted local file and queue entry')
        except OracClientError as exc:
            notification(f'Action failed: {exc}')
        finally:
            self._menu_open = False
        self._trigger_immediate_refresh()

    def onClick(self, control_id):
        if control_id == LIST_ID:
            self._open_job_actions()
        elif control_id == BTN_REFRESH:
            self._trigger_immediate_refresh()
        elif control_id == BTN_CLEAR:
            self._handle_clear()
        elif control_id == BTN_PREFETCH:
            self._handle_run_prefetch()
        elif control_id == BTN_CLOSE:
            self._shutdown()
            self.close()

    def onAction(self, action):
        if action in self.closing_actions:
            self._shutdown()
            self.close()
        elif action in self.context_actions:
            self._open_job_actions()

    def run(self):
        try:
            self.doModal()
        finally:
            self._shutdown()
            self.clearProperties()


def open_download_monitor(handle, params):
    """Opens the live-polling Orac Download Monitor dialog."""
    dlg = DownloadMonitor('download_monitor.xml')
    dlg.run()
    del dlg
