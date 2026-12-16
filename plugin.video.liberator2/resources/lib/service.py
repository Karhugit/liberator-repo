# -*- coding: utf-8 -*-
import json
import time
import xbmc
from core.kodi import clear_property, get_property, logger, notification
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

    def onAVStarted(self):
        raw = get_property(PLAYBACK_META_PROP)
        if not raw:
            self.meta = None
            self.intro = None
            self.outro = None
            self.intro_skipped = False
            return
        try:
            self.meta = json.loads(raw)
        except ValueError:
            self.meta = None
            self.intro = None
            self.outro = None
            self.intro_skipped = False
            return

        clear_property(PLAYBACK_META_PROP)
        self.total_time = self.getTotalTime()
        self.current_time = 0.0
        self.nextep_prompted = False
        self.marked_watched = False
        self.intro = _parse_segment(self.meta.get('intro'))
        self.outro = _parse_segment(self.meta.get('outro'))
        self.intro_skipped = False
        logger('PlayerService', f'Playback started: {self.meta.get("title")}')
        if self.intro:
            logger('PlayerService', f'Intro timestamps detected: {self.intro}')
        if self.outro:
            logger('PlayerService', f'Outro timestamps detected: {self.outro}')

        if not self.meta.get('start_from_beginning'):
            resume = float(self.meta.get('resume_point') or 0)
            if 0 < resume < 95 and self.total_time > 0:
                seek_sec = (resume / 100.0) * self.total_time
                if seek_sec > 10:
                    try:
                        current_pos = float(self.getTime() or 0.0)
                    except Exception:
                        current_pos = 0.0
                    if abs(current_pos - seek_sec) > 5.0:
                        self.seekTime(seek_sec)

    def poll_progress(self):
        if not self.meta or not self.isPlayingVideo():
            return
        try:
            self.current_time = self.getTime()
            if self.total_time <= 0:
                self.total_time = self.getTotalTime()
            if self.total_time <= 0:
                return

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
                self._sync_watched(100.0)
                self.marked_watched = True

            if (
                self.meta.get('media_type') == 'episode'
                and self.meta.get('next_episode')
                and not self.nextep_prompted
                and get_bool('nextep.auto_prompt', True)
                and 0 < remaining <= get_int('nextep.prompt_seconds', 30)
            ):
                self.nextep_prompted = True
                self._prompt_next_episode()
        except Exception as exc:
            logger('PlayerService', f'poll_progress error: {exc}')

    def _prompt_next_episode(self):
        next_ep = self.meta.get('next_episode')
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

    def onPlayBackStopped(self):
        self._on_playback_finish()

    def onPlayBackEnded(self):
        self._on_playback_finish()

    def _on_playback_finish(self):
        if not self.meta:
            return
        try:
            if not self.marked_watched and self.total_time > 0 and self.current_time > 10:
                pct = round((max(0.0, self.current_time - 5.0) / self.total_time) * 100.0, 1)
                if pct >= 95.0:
                    pct = 100.0
                self._sync_watched(pct)
        finally:
            self.meta = None
            self.intro = None
            self.outro = None
            self.intro_skipped = False

    def _sync_watched(self, percent):
        if not self.meta:
            return
        req = {
            'type': self.meta.get('media_type', 'movie'),
            'percent_watched': percent,
        }
        raw_tmdb = self.meta.get('tmdb_id')
        if raw_tmdb is not None and str(raw_tmdb).strip().isdigit():
            req['tmdb_id'] = int(str(raw_tmdb).strip())
        elif not self.meta.get('anilist_id'):
            return
        if req['type'] == 'episode':
            req['season'] = int(self.meta['season'])
            req['episode'] = int(self.meta['episode'])
        if self.meta.get('anilist_id'):
            req['anilist_id'] = str(self.meta['anilist_id'])
        if self.meta.get('absolute_episode'):
            req['absolute_episode'] = str(self.meta['absolute_episode'])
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
            elif orac_profile_enabled() and orac_profile_name():
                now = time.time()
                if now - self._last_profile_poll >= 300:
                    self._last_profile_poll = now
                    sync_active_profile(force=False, notify=False)
            if self.waitForAbort(1):
                break
        logger('Service', 'Liberator 2 service stopped')


if __name__ == '__main__':
    LiberatorService().run()
