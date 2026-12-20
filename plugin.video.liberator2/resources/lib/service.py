# -*- coding: utf-8 -*-
import json
import threading
import time
import xbmc
from core.kodi import clear_property, get_property, kodi_refresh, logger, notification
from core.profiles import PROFILE_APPLYING_PROP, restore_local_settings, sync_active_profile
from core.settings import get_bool, get_int, orac_profile_enabled, orac_profile_name, skip_intro
from orac.client import OracClientError, get_orac_client
from playback.player import PLAYBACK_META_PROP
from playback.sources import play as start_next_episode_play
from windows.next_episode import NextEpisode


def _parse_segment(raw_seg):
    """Normalizes an IntroDB segment dict or JSON string into a dict (or None)."""
    if isinstance(raw_seg, str) and raw_seg.strip():
        try:
            raw_seg = json.loads(raw_seg)
        except Exception:
            return None
    return raw_seg if isinstance(raw_seg, dict) else None


class LiberatorPlayer(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.meta = None
        self.total_time = 0.0
        self.current_time = 0.0
        self.nextep_prompted = False
        self.marked_watched = False
        self.intro = None
        self.outro = None
        self.intro_skipped = False
        self.last_progress_point = 0
        self.last_synced_pct = 0.0
        self._lock = threading.RLock()
        self._av_started = False
        self._resume_applied = False
        self._playing_file = ''
        self._not_playing_ticks = 0

    def _reset_session(self):
        self.meta = None
        self.total_time = 0.0
        self.current_time = 0.0
        self.nextep_prompted = False
        self.marked_watched = False
        self.intro = None
        self.outro = None
        self.intro_skipped = False
        self.last_progress_point = 0
        self.last_synced_pct = 0.0
        self._av_started = False
        self._resume_applied = False
        self._playing_file = ''
        self._not_playing_ticks = 0

    def _get_playing_file(self):
        try:
            return self.getPlayingFile() or ''
        except Exception:
            return ''

    def _apply_resume_seek(self):
        if self._resume_applied or not self.meta:
            return
        if self.total_time <= 0:
            try:
                self.total_time = float(self.getTotalTime() or 0.0)
            except Exception:
                self.total_time = 0.0
        if self.total_time <= 0:
            return
        self._resume_applied = True
        if not self.meta.get('start_from_beginning'):
            resume = float(self.meta.get('resume_point') or 0)
            if 0 < resume < 95:
                seek_sec = (resume / 100.0) * self.total_time
                if seek_sec > 10:
                    self.last_progress_point = int(resume // 5) * 5
                    self.last_synced_pct = resume
                    try:
                        current_pos = float(self.getTime() or 0.0)
                    except Exception:
                        current_pos = 0.0
                    if abs(current_pos - seek_sec) > 5.0:
                        self.seekTime(seek_sec)

    def _load_playback_meta(self, from_av_started=False):
        with self._lock:
            raw = get_property(PLAYBACK_META_PROP)
            if not raw:
                if from_av_started and self.meta:
                    current_file = self._get_playing_file()
                    same_file = bool(current_file and self._playing_file and current_file == self._playing_file)
                    if same_file or (not self._av_started and (not current_file or not self._playing_file)):
                        self._av_started = True
                        self._playing_file = current_file or self._playing_file
                        self._apply_resume_seek()
                        logger('PlayerService', f'onAVStarted confirmed active session: {self.meta.get("title")}')
                        return True
                self._reset_session()
                return False
            try:
                meta = json.loads(raw)
            except ValueError:
                self._reset_session()
                return False

            clear_property(PLAYBACK_META_PROP)
            self.meta = meta
            try:
                self.total_time = float(self.getTotalTime() or 0.0)
            except Exception:
                self.total_time = 0.0
            self.current_time = 0.0
            self.nextep_prompted = False
            self.marked_watched = False
            self.intro = _parse_segment(self.meta.get('intro'))
            self.outro = _parse_segment(self.meta.get('outro'))
            self.intro_skipped = False
            self.last_progress_point = 0
            self.last_synced_pct = 0.0
            self._av_started = bool(from_av_started)
            self._resume_applied = False
            self._playing_file = self._get_playing_file()
            self._not_playing_ticks = 0
            source = 'onAVStarted' if from_av_started else 'poll_progress'
            logger('PlayerService', f'Playback started ({source}): {self.meta.get("title")}')
            if self.intro:
                logger('PlayerService', f'Intro timestamps detected: {self.intro}')
            if self.outro:
                logger('PlayerService', f'Outro timestamps detected: {self.outro}')

            self._apply_resume_seek()
            return True

    def onAVStarted(self):
        self._load_playback_meta(from_av_started=True)

    def poll_progress(self):
        if not self.isPlayingVideo():
            return
        sync_pct = None
        meta_snapshot = None
        should_prompt_next_ep = False
        with self._lock:
            self._not_playing_ticks = 0
            if not self.meta:
                if get_property(PLAYBACK_META_PROP):
                    if not self._load_playback_meta(from_av_started=False):
                        return
                else:
                    return
            try:
                self.current_time = self.getTime()
                if self.total_time <= 0:
                    self.total_time = self.getTotalTime()
                if self.total_time <= 0:
                    return

                self._apply_resume_seek()
                remaining = self.total_time - self.current_time
                pct = (self.current_time / self.total_time) * 100.0

                if (
                    self.meta.get('media_type') == 'episode'
                    and not self.intro_skipped
                    and self.intro
                    and skip_intro()
                ):
                    try:
                        intro_start = float(self.intro.get('start_sec', self.intro.get('start', 0)) or 0)
                        intro_end = float(self.intro.get('end_sec', self.intro.get('end', 0)) or 0)
                        if intro_end > intro_start and intro_end > 0 and intro_end < self.total_time:
                            if self.current_time >= intro_end:
                                self.intro_skipped = True
                            elif self.current_time >= intro_start:
                                logger(
                                    'PlayerService',
                                    f'Skipping intro: seeking from {self.current_time:.1f}s to {intro_end:.1f}s',
                                )
                                self.seekTime(intro_end)
                                self.intro_skipped = True
                                notification('Skipped Intro', 3000)
                    except Exception as exc:
                        logger('PlayerService', f'Error skipping intro: {exc}')

                if pct >= 90.0 and not self.marked_watched:
                    sync_pct = 100.0
                    meta_snapshot = dict(self.meta)
                    self.marked_watched = True
                    self.last_progress_point = 100
                    self.last_synced_pct = 100.0
                elif not self.marked_watched and self.current_time > 10 and pct >= self.last_progress_point + 5:
                    self.last_progress_point = int(pct // 5) * 5
                    rounded_pct = round(pct, 1)
                    sync_pct = rounded_pct
                    meta_snapshot = dict(self.meta)
                    self.last_synced_pct = rounded_pct

                if (
                    self.meta.get('media_type') == 'episode'
                    and self.meta.get('next_episode')
                    and not self.nextep_prompted
                    and get_bool('nextep.auto_prompt', True)
                    and 0 < remaining <= get_int('nextep.prompt_seconds', 30)
                ):
                    self.nextep_prompted = True
                    should_prompt_next_ep = True
                    if meta_snapshot is None:
                        meta_snapshot = dict(self.meta)
            except Exception as exc:
                logger('PlayerService', f'poll_progress error: {exc}')

        if sync_pct is not None:
            self._sync_watched(sync_pct, meta=meta_snapshot)
        if should_prompt_next_ep:
            self._prompt_next_episode(meta=meta_snapshot)

    def _prompt_next_episode(self, meta=None):
        meta = meta or self.meta
        if not meta:
            return
        next_ep = meta.get('next_episode')
        if not next_ep:
            return
        action = NextEpisode('next_episode.xml', meta=next_ep).run()
        if action == 'play':
            self.stop()
            start_next_episode_play(-1, {
                'media_type': 'episode',
                'tmdb_id': str(next_ep['tmdb_id']),
                'season': str(next_ep['season']),
                'episode': str(next_ep['episode']),
                'title': next_ep['title'],
                'direct_play': 'true',
            })

    def onPlayBackPaused(self):
        sync_pct = None
        meta_snapshot = None
        with self._lock:
            if not self.meta or self.marked_watched or self.total_time <= 0:
                return
            try:
                self.current_time = float(self.getTime() or 0.0)
                pct = round((self.current_time / self.total_time) * 100.0, 1)
                if self.current_time > 10 and 0 < pct < 90.0 and abs(pct - self.last_synced_pct) >= 1.0:
                    sync_pct = pct
                    meta_snapshot = dict(self.meta)
                    self.last_synced_pct = pct
                    self.last_progress_point = max(self.last_progress_point, int(pct // 5) * 5)
            except Exception as exc:
                logger('PlayerService', f'onPlayBackPaused error: {exc}')
        if sync_pct is not None:
            self._sync_watched(sync_pct, meta=meta_snapshot)

    def onPlayBackStopped(self):
        self._on_playback_finish()

    def onPlayBackEnded(self):
        self._on_playback_finish()

    def check_playback_stopped(self):
        should_finish = False
        with self._lock:
            if not self.meta:
                self._not_playing_ticks = 0
                return
            self._not_playing_ticks += 1
            if self._not_playing_ticks < 2:
                return
            should_finish = True
        if should_finish:
            logger('PlayerService', 'Playback ended without callback; finalizing watched sync')
            self._on_playback_finish()

    def _on_playback_finish(self):
        sync_pct = None
        meta_snapshot = None
        was_marked = False
        with self._lock:
            if not self.meta:
                return
            try:
                meta_snapshot = dict(self.meta)
                was_marked = self.marked_watched
                if not self.marked_watched and self.total_time > 0 and self.current_time > 10:
                    pct = round((max(0.0, self.current_time - 5.0) / self.total_time) * 100.0, 1)
                    if pct >= 95.0:
                        pct = 100.0
                    sync_pct = pct
            finally:
                self._reset_session()
        if sync_pct is not None:
            self._sync_watched(sync_pct, meta=meta_snapshot)
        if sync_pct is not None or was_marked:
            kodi_refresh()

    def _sync_watched(self, percent, meta=None):
        meta = meta or self.meta
        if not meta:
            return
        req = {
            'type': meta.get('media_type', 'movie'),
            'percent_watched': percent,
        }
        raw_tmdb = meta.get('tmdb_id')
        if raw_tmdb is not None and str(raw_tmdb).strip().isdigit():
            req['tmdb_id'] = int(str(raw_tmdb).strip())
        elif not meta.get('anilist_id'):
            return
        if req['type'] == 'episode':
            req['season'] = int(meta['season'])
            req['episode'] = int(meta['episode'])
        if meta.get('anilist_id'):
            req['anilist_id'] = str(meta['anilist_id'])
        if meta.get('absolute_episode'):
            req['absolute_episode'] = str(meta['absolute_episode'])
        try:
            get_orac_client().mark_watched(req)
            logger('PlayerService', f'Synced watched={percent}% to Orac: {req}')
        except OracClientError as exc:
            logger('PlayerService', f'Failed to sync watched status: {exc}')


class LiberatorService(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self._last_profile_mode = orac_profile_enabled()
        self._last_profile_name = orac_profile_name()
        self._last_profile_poll = 0.0

    def onSettingsChanged(self):
        if get_property(PROFILE_APPLYING_PROP) == 'true':
            return
        enabled = orac_profile_enabled()
        name = orac_profile_name()
        prev_enabled = self._last_profile_mode
        prev_name = self._last_profile_name
        self._last_profile_mode = enabled
        self._last_profile_name = name

        if prev_enabled and not enabled:
            restore_local_settings()
        elif enabled and name and (not prev_enabled or name != prev_name):
            sync_active_profile(force=True, notify=False)
            self._last_profile_poll = time.time()

    def run(self):
        logger('Service', 'Liberator 2 service started')
        player = LiberatorPlayer()
        if orac_profile_enabled() and orac_profile_name():
            sync_active_profile(force=False, notify=False)
            self._last_profile_poll = time.time()

        while not self.abortRequested():
            is_playing = player.isPlayingVideo()
            if is_playing:
                player.poll_progress()
            else:
                player.check_playback_stopped()
                if orac_profile_enabled() and orac_profile_name():
                    now = time.time()
                    if now - self._last_profile_poll >= 300:
                        self._last_profile_poll = now
                        sync_active_profile(force=False, notify=False)
            if self.waitForAbort(1):
                break
        logger('Service', 'Liberator 2 service stopped')


if __name__ == '__main__':
    LiberatorService().run()
