# -*- coding: utf-8 -*-
"""Filter-based External (TMDb Discover) Index Builder dialog for Liberator 2."""
import json

from core.kodi import (
    container_refresh,
    dialog_confirm,
    dialog_input,
    dialog_multiselect,
    dialog_ok,
    dialog_select,
    dialog_select_items,
    get_icon,
    logger,
    notification,
)
from orac.client import OracClientError, get_orac_client
from windows.base import BaseDialog
from windows.internal_indexer import MOVIE_GENRES, TVSHOW_GENRES, validate_date_filter

FILTER_LIST_ID = 2100
SAVE_BUTTON_ID = 10
EXIT_BUTTON_ID = 11

STATUS_TVSHOWS = [
    {'name': 'Returning Series', 'id': 0},
    {'name': 'Ended', 'id': 1},
    {'name': 'In Production', 'id': 2},
    {'name': 'Planned', 'id': 3},
    {'name': 'Pilot', 'id': 4},
    {'name': 'Canceled', 'id': 5},
]

MOVIE_CERTIFICATIONS = [
    {'name': 'G', 'id': 'G'},
    {'name': 'PG', 'id': 'PG'},
    {'name': 'PG-13', 'id': 'PG-13'},
    {'name': 'R', 'id': 'R'},
    {'name': 'NC-17', 'id': 'NC-17'},
    {'name': 'NR', 'id': 'NR'},
]

MOVIE_RELEASE_FILTERS = [
    {'name': 'Exclude Unreleased', 'id': 'exclude_unreleased'},
    {'name': 'Digital / Streaming / Physical Only', 'id': 'digital_only'},
]

TV_RELEASE_FILTERS = [
    {'name': 'Exclude Unreleased', 'id': 'exclude_unreleased'},
]

DEFAULT_MOVIE_MIN_VOTES = '50'
DEFAULT_TV_MIN_VOTES = '25'

LANGUAGES = [
    {'name': 'Arabic', 'id': 'ar'}, {'name': 'Bosnian', 'id': 'bs'},
    {'name': 'Bulgarian', 'id': 'bg'}, {'name': 'Chinese', 'id': 'zh'},
    {'name': 'Croatian', 'id': 'hr'}, {'name': 'Dutch', 'id': 'nl'},
    {'name': 'English', 'id': 'en'}, {'name': 'Finnish', 'id': 'fi'},
    {'name': 'French', 'id': 'fr'}, {'name': 'German', 'id': 'de'},
    {'name': 'Greek', 'id': 'el'}, {'name': 'Hebrew', 'id': 'he'},
    {'name': 'Hindi', 'id': 'hi'}, {'name': 'Hungarian', 'id': 'hu'},
    {'name': 'Icelandic', 'id': 'is'}, {'name': 'Italian', 'id': 'it'},
    {'name': 'Japanese', 'id': 'ja'}, {'name': 'Korean', 'id': 'ko'},
    {'name': 'Macedonian', 'id': 'mk'}, {'name': 'Norwegian', 'id': 'no'},
    {'name': 'Persian', 'id': 'fa'}, {'name': 'Polish', 'id': 'pl'},
    {'name': 'Portuguese', 'id': 'pt'}, {'name': 'Punjabi', 'id': 'pa'},
    {'name': 'Romanian', 'id': 'ro'}, {'name': 'Russian', 'id': 'ru'},
    {'name': 'Serbian', 'id': 'sr'}, {'name': 'Slovenian', 'id': 'sl'},
    {'name': 'Spanish', 'id': 'es'}, {'name': 'Swedish', 'id': 'sv'},
    {'name': 'Turkish', 'id': 'tr'}, {'name': 'Ukrainian', 'id': 'uk'},
]

UI_LANGUAGES = sorted([
    {'name': 'English (US)', 'id': 'en-US'},
    {'name': 'English (UK)', 'id': 'en-GB'},
    {'name': 'English (Canada)', 'id': 'en-CA'},
    {'name': 'English (Australia)', 'id': 'en-AU'},
    {'name': 'Spanish (Spain)', 'id': 'es-ES'},
    {'name': 'Spanish (Mexico)', 'id': 'es-MX'},
    {'name': 'French (France)', 'id': 'fr-FR'},
    {'name': 'French (Canada)', 'id': 'fr-CA'},
    {'name': 'German', 'id': 'de-DE'},
    {'name': 'Italian', 'id': 'it-IT'},
    {'name': 'Portuguese (Portugal)', 'id': 'pt-PT'},
    {'name': 'Portuguese (Brazil)', 'id': 'pt-BR'},
    {'name': 'Japanese', 'id': 'ja-JP'},
    {'name': 'Korean', 'id': 'ko-KR'},
    {'name': 'Chinese (Simplified)', 'id': 'zh-CN'},
    {'name': 'Chinese (Traditional)', 'id': 'zh-TW'},
    {'name': 'Arabic', 'id': 'ar-SA'},
    {'name': 'Russian', 'id': 'ru-RU'},
    {'name': 'Hindi', 'id': 'hi-IN'},
    {'name': 'Dutch', 'id': 'nl-NL'},
    {'name': 'Polish', 'id': 'pl-PL'},
    {'name': 'Swedish', 'id': 'sv-SE'},
    {'name': 'Danish', 'id': 'da-DK'},
    {'name': 'Norwegian', 'id': 'no-NO'},
    {'name': 'Finnish', 'id': 'fi-FI'},
    {'name': 'Turkish', 'id': 'tr-TR'},
    {'name': 'Thai', 'id': 'th-TH'},
    {'name': 'Vietnamese', 'id': 'vi-VN'},
    {'name': 'Indonesian', 'id': 'id-ID'},
    {'name': 'Hebrew', 'id': 'he-IL'},
    {'name': 'Czech', 'id': 'cs-CZ'},
    {'name': 'Hungarian', 'id': 'hu-HU'},
    {'name': 'Romanian', 'id': 'ro-RO'},
    {'name': 'Ukrainian', 'id': 'uk-UA'},
    {'name': 'Greek', 'id': 'el-GR'},
    {'name': 'Bulgarian', 'id': 'bg-BG'},
], key=lambda x: x['name'])

REGIONS = [
    {'id': 'AF', 'name': 'Afghanistan'}, {'id': 'AL', 'name': 'Albania'}, {'id': 'DZ', 'name': 'Algeria'},
    {'id': 'AQ', 'name': 'Antarctica'}, {'id': 'AR', 'name': 'Argentina'}, {'id': 'AM', 'name': 'Armenia'},
    {'id': 'AU', 'name': 'Australia'}, {'id': 'AT', 'name': 'Austria'}, {'id': 'BD', 'name': 'Bangladesh'},
    {'id': 'BY', 'name': 'Belarus'}, {'id': 'BE', 'name': 'Belgium'}, {'id': 'BR', 'name': 'Brazil'},
    {'id': 'BG', 'name': 'Bulgaria'}, {'id': 'KH', 'name': 'Cambodia'}, {'id': 'CA', 'name': 'Canada'},
    {'id': 'CL', 'name': 'Chile'}, {'id': 'CN', 'name': 'China'}, {'id': 'HR', 'name': 'Croatia'},
    {'id': 'CZ', 'name': 'Czech Republic'}, {'id': 'DK', 'name': 'Denmark'}, {'id': 'EG', 'name': 'Egypt'},
    {'id': 'FI', 'name': 'Finland'}, {'id': 'FR', 'name': 'France'}, {'id': 'DE', 'name': 'Germany'},
    {'id': 'GR', 'name': 'Greece'}, {'id': 'HK', 'name': 'Hong Kong'}, {'id': 'HU', 'name': 'Hungary'},
    {'id': 'IS', 'name': 'Iceland'}, {'id': 'IN', 'name': 'India'}, {'id': 'ID', 'name': 'Indonesia'},
    {'id': 'IR', 'name': 'Iran'}, {'id': 'IQ', 'name': 'Iraq'}, {'id': 'IE', 'name': 'Ireland'},
    {'id': 'IL', 'name': 'Israel'}, {'id': 'IT', 'name': 'Italy'}, {'id': 'JP', 'name': 'Japan'},
    {'id': 'MY', 'name': 'Malaysia'}, {'id': 'NP', 'name': 'Nepal'}, {'id': 'NL', 'name': 'Netherlands'},
    {'id': 'NZ', 'name': 'New Zealand'}, {'id': 'NO', 'name': 'Norway'}, {'id': 'PK', 'name': 'Pakistan'},
    {'id': 'PY', 'name': 'Paraguay'}, {'id': 'PE', 'name': 'Peru'}, {'id': 'PH', 'name': 'Philippines'},
    {'id': 'PL', 'name': 'Poland'}, {'id': 'PT', 'name': 'Portugal'}, {'id': 'PR', 'name': 'Puerto Rico'},
    {'id': 'RO', 'name': 'Romania'}, {'id': 'RU', 'name': 'Russia'}, {'id': 'SA', 'name': 'Saudi Arabia'},
    {'id': 'RS', 'name': 'Serbia'}, {'id': 'SG', 'name': 'Singapore'}, {'id': 'SK', 'name': 'Slovakia'},
    {'id': 'SI', 'name': 'Slovenia'}, {'id': 'ZA', 'name': 'South Africa'}, {'id': 'ES', 'name': 'Spain'},
    {'id': 'LK', 'name': 'Sri Lanka'}, {'id': 'SE', 'name': 'Sweden'}, {'id': 'CH', 'name': 'Switzerland'},
    {'id': 'TH', 'name': 'Thailand'}, {'id': 'TR', 'name': 'Turkey'}, {'id': 'UA', 'name': 'Ukraine'},
    {'id': 'AE', 'name': 'UAE'}, {'id': 'GB', 'name': 'UK'}, {'id': 'US', 'name': 'USA'},
    {'id': 'UY', 'name': 'Uruguay'}, {'id': 'VE', 'name': 'Venezuela'}, {'id': 'VN', 'name': 'Viet Nam'},
    {'id': 'YE', 'name': 'Yemen'}, {'id': 'ZW', 'name': 'Zimbabwe'},
]

NETWORKS = sorted([
    {'id': 2, 'name': 'ABC'}, {'id': 3, 'name': 'BBC 3'}, {'id': 4, 'name': 'BBC 1'},
    {'id': 6, 'name': 'NBC'}, {'id': 9, 'name': 'ITV'}, {'id': 10, 'name': 'Discovery Health'},
    {'id': 13, 'name': 'Nickelodeon'}, {'id': 14, 'name': 'PBS'}, {'id': 15, 'name': 'CBBC'},
    {'id': 16, 'name': 'CBS'}, {'id': 17, 'name': 'MTV2'}, {'id': 18, 'name': 'ABC TV'},
    {'id': 19, 'name': 'FOX'}, {'id': 21, 'name': 'The WB'}, {'id': 22, 'name': 'Discovery kids'},
    {'id': 23, 'name': 'CBC'}, {'id': 24, 'name': 'BET'}, {'id': 26, 'name': 'Channel 4'},
    {'id': 29, 'name': 'ESPN'}, {'id': 30, 'name': 'USA Network'}, {'id': 33, 'name': 'MTV'},
    {'id': 34, 'name': 'Lifetime'}, {'id': 35, 'name': 'Nick Junior'}, {'id': 37, 'name': 'MSNBC'},
    {'id': 41, 'name': 'TNT'}, {'id': 43, 'name': 'National Geographic'}, {'id': 44, 'name': 'Disney XD'},
    {'id': 47, 'name': 'Comedy Central'}, {'id': 49, 'name': 'HBO'}, {'id': 51, 'name': 'The Comedy Network'},
    {'id': 54, 'name': 'Disney Channel'}, {'id': 55, 'name': 'Spike'}, {'id': 56, 'name': 'Cartoon Network'},
    {'id': 64, 'name': 'Discovery Channel'}, {'id': 65, 'name': 'History Channel'}, {'id': 66, 'name': 'Nine Network'},
    {'id': 67, 'name': 'Showtime'}, {'id': 68, 'name': 'TBS'}, {'id': 71, 'name': 'The CW'},
    {'id': 74, 'name': 'Bravo'}, {'id': 75, 'name': 'ABC Family'}, {'id': 76, 'name': 'E!'},
    {'id': 77, 'name': 'Syfy'}, {'id': 80, 'name': 'Adult Swim'}, {'id': 84, 'name': 'TLC'},
    {'id': 88, 'name': 'FX'}, {'id': 91, 'name': 'Animal Planet'}, {'id': 99, 'name': 'Channel 5'},
    {'id': 100, 'name': 'BBC 4'}, {'id': 102, 'name': 'The Comedy Channel'}, {'id': 106, 'name': 'Discovery'},
    {'id': 110, 'name': 'CTV'}, {'id': 113, 'name': 'Fuse'}, {'id': 115, 'name': 'Sky Living'},
    {'id': 126, 'name': 'BBC Choice'}, {'id': 127, 'name': 'LWT'}, {'id': 129, 'name': 'A&E'},
    {'id': 132, 'name': 'Oxygen'}, {'id': 136, 'name': 'E4'}, {'id': 149, 'name': 'ITV2'},
    {'id': 158, 'name': 'VH1'}, {'id': 174, 'name': 'AMC'}, {'id': 202, 'name': 'WGN America'},
    {'id': 209, 'name': 'Travel Channel'}, {'id': 210, 'name': 'HGTV'}, {'id': 211, 'name': 'Prime Time'},
    {'id': 213, 'name': 'Netflix'}, {'id': 214, 'name': 'Sky 1'}, {'id': 217, 'name': 'Cartoon Network (217)'},
    {'id': 224, 'name': 'Nicktoons'}, {'id': 243, 'name': 'Fox Reality'}, {'id': 244, 'name': 'Investigation Discovery'},
    {'id': 245, 'name': 'The Movie Network'}, {'id': 247, 'name': 'YouTube'}, {'id': 251, 'name': 'Audience'},
    {'id': 261, 'name': 'ITV4'}, {'id': 265, 'name': 'Soho'}, {'id': 281, 'name': 'Disney Jr'},
    {'id': 286, 'name': 'Nickelodeon (286)'}, {'id': 298, 'name': 'More4'}, {'id': 303, 'name': 'Fox (303)'},
    {'id': 312, 'name': 'Bravo (312)'}, {'id': 318, 'name': 'Starz'}, {'id': 332, 'name': 'BBC 2'},
    {'id': 359, 'name': 'Cinemax'}, {'id': 364, 'name': 'truTV'}, {'id': 382, 'name': 'UK Gold'},
    {'id': 384, 'name': 'Hallmark Channel'}, {'id': 388, 'name': 'UK Dave'}, {'id': 397, 'name': 'TV Land'},
    {'id': 405, 'name': 'Sky 2'}, {'id': 453, 'name': 'Hulu'}, {'id': 1431, 'name': 'Sky One'},
    {'id': 1755, 'name': 'Sky History'}, {'id': 4148, 'name': 'Sky Documentaries'},
], key=lambda k: k['name'])

WATCH_PROVIDERS_MOVIES = [
    {'name': 'Netflix', 'id': 8}, {'name': 'Amazon Prime Video', 'id': 9},
    {'name': 'Disney Plus', 'id': 337}, {'name': 'Google Play Movies', 'id': 3},
    {'name': 'Sun Nxt', 'id': 309}, {'name': 'Apple TV', 'id': 2},
    {'name': 'MUBI', 'id': 11}, {'name': 'Apple TV Plus', 'id': 350},
    {'name': 'fuboTV', 'id': 257}, {'name': 'Classix', 'id': 445},
    {'name': 'Hulu', 'id': 15}, {'name': 'Curiosity Stream', 'id': 190},
    {'name': 'Paramount Plus', 'id': 531}, {'name': 'GuideDoc', 'id': 100},
    {'name': 'Public Domain Movies', 'id': 638}, {'name': 'HBO Max', 'id': 384},
    {'name': 'Netflix Kids', 'id': 175}, {'name': 'Eventive', 'id': 677},
    {'name': 'Spamflix', 'id': 521}, {'name': 'AMC+', 'id': 526},
    {'name': 'Cultpix', 'id': 692}, {'name': 'DOCSVILLE', 'id': 475},
    {'name': 'Peacock', 'id': 386}, {'name': 'VIX', 'id': 457},
    {'name': 'FilmBox+', 'id': 701}, {'name': 'Peacock Premium', 'id': 387},
    {'name': 'Amazon Video', 'id': 10}, {'name': 'Crunchyroll', 'id': 283},
    {'name': 'YouTube', 'id': 192}, {'name': 'Magellan TV', 'id': 551},
    {'name': 'BroadwayHD', 'id': 554}, {'name': 'BritBox', 'id': 151},
    {'name': 'Pluto TV', 'id': 300}, {'name': 'Starz', 'id': 43},
    {'name': 'The Roku Channel', 'id': 207}, {'name': 'YouTube Premium', 'id': 188},
    {'name': 'YouTube Free', 'id': 235}, {'name': 'Hoopla', 'id': 212},
    {'name': 'The CW', 'id': 83}, {'name': 'Vudu', 'id': 7},
    {'name': 'VUDU Free', 'id': 332}, {'name': 'Criterion Channel', 'id': 258},
    {'name': 'Showtime', 'id': 37}, {'name': 'PBS', 'id': 209},
    {'name': 'Tubi TV', 'id': 73}, {'name': 'Kanopy', 'id': 191},
    {'name': 'Crackle', 'id': 12}, {'name': 'MGM Plus', 'id': 34},
    {'name': 'Shudder', 'id': 99}, {'name': 'Screambox', 'id': 185},
    {'name': 'Acorn TV', 'id': 87}, {'name': 'Sundance Now', 'id': 143},
    {'name': 'HiDive', 'id': 430}, {'name': 'Discovery Plus', 'id': 520},
    {'name': 'ARROW', 'id': 529}, {'name': 'Plex', 'id': 538},
    {'name': 'Freevee', 'id': 613}, {'name': 'Viaplay', 'id': 76},
]

WATCH_PROVIDERS_TVSHOWS = [
    {'name': 'Netflix', 'id': 8}, {'name': 'Amazon Prime Video', 'id': 9},
    {'name': 'Disney +', 'id': 337}, {'name': 'Apple TV', 'id': 2},
    {'name': 'Google Play Movies', 'id': 3}, {'name': 'Hulu', 'id': 15},
    {'name': 'MUBI', 'id': 11}, {'name': 'fuboTV', 'id': 257},
    {'name': 'Paramount +', 'id': 531}, {'name': 'HBO Max', 'id': 384},
    {'name': 'Max', 'id': 1899}, {'name': 'Netflix Kids', 'id': 175},
    {'name': 'Apple TV +', 'id': 350}, {'name': 'Peacock', 'id': 386},
    {'name': 'Peacock Premium', 'id': 387}, {'name': 'Amazon Video', 'id': 10},
    {'name': 'Crunchyroll', 'id': 283}, {'name': 'YouTube', 'id': 192},
    {'name': 'BritBox', 'id': 151}, {'name': 'Pluto TV', 'id': 300},
    {'name': 'The Roku Channel', 'id': 207}, {'name': 'YouTube Premium', 'id': 188},
    {'name': 'The CW', 'id': 83}, {'name': 'Vudu', 'id': 7},
    {'name': 'Starz', 'id': 43}, {'name': 'Showtime', 'id': 37},
    {'name': 'PBS', 'id': 209}, {'name': 'Tubi TV', 'id': 73},
    {'name': 'Kanopy', 'id': 191}, {'name': 'Crackle', 'id': 12},
    {'name': 'AMC', 'id': 80}, {'name': 'NBC', 'id': 79},
    {'name': 'MGM +', 'id': 34}, {'name': 'Shudder', 'id': 99},
    {'name': 'Acorn TV', 'id': 87}, {'name': 'Sundance Now', 'id': 143},
    {'name': 'HiDive', 'id': 430}, {'name': 'Discovery+', 'id': 520},
    {'name': 'Plex', 'id': 538}, {'name': 'Freevee', 'id': 613},
    {'name': 'Viaplay', 'id': 76},
]

MOVIE_SORTS = [
    {'name': 'Popularity (asc)', 'id': 'popularity.asc'},
    {'name': 'Popularity (desc)', 'id': 'popularity.desc'},
    {'name': 'Release Date (asc)', 'id': 'primary_release_date.asc'},
    {'name': 'Release Date (desc)', 'id': 'primary_release_date.desc'},
    {'name': 'Total Revenue (asc)', 'id': 'revenue.asc'},
    {'name': 'Total Revenue (desc)', 'id': 'revenue.desc'},
    {'name': 'Title (asc)', 'id': 'original_title.asc'},
    {'name': 'Title (desc)', 'id': 'original_title.desc'},
    {'name': 'Rating (asc)', 'id': 'vote_average.asc'},
    {'name': 'Rating (desc)', 'id': 'vote_average.desc'},
    {'name': 'Random', 'id': 'random'},
]

TVSHOW_SORTS = [
    {'name': 'Popularity (asc)', 'id': 'popularity.asc'},
    {'name': 'Popularity (desc)', 'id': 'popularity.desc'},
    {'name': 'First Aired (asc)', 'id': 'first_air_date.asc'},
    {'name': 'First Aired (desc)', 'id': 'first_air_date.desc'},
    {'name': 'Rating (asc)', 'id': 'vote_average.asc'},
    {'name': 'Rating (desc)', 'id': 'vote_average.desc'},
    {'name': 'Random', 'id': 'random'},
]

DISCOVER_ITEMS_MOVIES = {
    'primary_release_date_gte': {
        'label': 'Primary Release Date >=',
        'filter_key': 'primary_release_date.gte',
        'action': 'date',
        'name_format': 'from {}',
        'icon': 'discover',
    },
    'primary_release_date_lte': {
        'label': 'Primary Release Date <=',
        'filter_key': 'primary_release_date.lte',
        'action': 'date',
        'name_format': 'up to {}',
        'icon': 'discover',
    },
    'with_certification': {
        'label': 'Certification',
        'filter_key': 'certification',
        'action': 'certifications',
        'name_format': '{}',
        'icon': 'settings',
    },
    'with_certification_and_lower': {
        'label': 'Certification (& lower)',
        'filter_key': 'certification.lte',
        'action': 'certification_and_lowers',
        'name_format': '{}',
        'icon': 'settings',
    },
    'with_cast': {
        'label': 'Include Cast',
        'filter_key': 'with_cast',
        'action': 'casts',
        'name_format': 'with {}',
        'icon': 'genre_family',
    },
    'with_adult': {
        'label': 'Include Adult',
        'filter_key': 'include_adult',
        'action': 'adult',
        'name_format': 'Include Adult',
        'icon': 'settings',
    },
}

DISCOVER_ITEMS_TVSHOWS = {
    'with_lists': {
        'label': 'Lists',
        'filter_key': 'with_lists',
        'action': 'lists',
        'name_format': 'Lists: {}',
        'icon': 'lists',
    },
    'first_air_date_gte': {
        'label': 'First Air Date >=',
        'filter_key': 'first_air_date.gte',
        'action': 'date',
        'name_format': 'from {}',
        'icon': 'discover',
    },
    'first_air_date_lte': {
        'label': 'First Air Date <=',
        'filter_key': 'first_air_date.lte',
        'action': 'date',
        'name_format': 'up to {}',
        'icon': 'discover',
    },
    'air_date_gte': {
        'label': 'Air Date >=',
        'filter_key': 'air_date.gte',
        'action': 'date',
        'name_format': 'from {}',
        'icon': 'discover',
    },
    'air_date_lte': {
        'label': 'Air Date <=',
        'filter_key': 'air_date.lte',
        'action': 'date',
        'name_format': 'up to {}',
        'icon': 'discover',
    },
    'with_networks': {
        'label': 'Networks',
        'filter_key': 'with_networks',
        'action': 'networks',
        'name_format': '{}',
        'icon': 'tv',
    },
    'with_status': {
        'label': 'TV Show Status',
        'filter_key': 'with_status',
        'action': 'status',
        'name_format': '{}',
        'icon': 'settings',
    },
}

DISCOVER_ITEMS_SHARED = {
    'with_genres': {
        'label': 'With Genres',
        'filter_key': 'with_genres',
        'action': 'genres',
        'name_format': '{}',
        'icon': 'genres',
    },
    'without_genres': {
        'label': 'Without Genres',
        'filter_key': 'without_genres',
        'action': 'genres',
        'name_format': 'exclude {}',
        'icon': 'genres',
    },
    'with_original_language': {
        'label': 'With Original Language',
        'filter_key': 'with_original_language',
        'action': 'languages',
        'name_format': '{}',
        'icon': 'discover',
    },
    'with_provider': {
        'label': 'Provider',
        'filter_key': 'with_watch_providers',
        'action': 'provider',
        'name_format': '{}',
        'icon': 'tmdb',
    },
    'with_keywords': {
        'label': 'With Keywords',
        'filter_key': 'with_keywords',
        'action': 'keywords',
        'name_format': 'Keywords: {}',
        'icon': 'tmdb',
    },
    'with_rating': {
        'label': 'Minimum Rating',
        'filter_key': 'vote_average.gte',
        'action': 'ratings',
        'name_format': '{}+',
        'icon': 'trending',
    },
    'with_rating_votes': {
        'label': 'Minimum Number of Votes',
        'filter_key': 'vote_count.gte',
        'action': 'votes',
        'name_format': '{} votes',
        'icon': 'trending',
    },
    'release_filter': {
        'label': 'Release Filter',
        'filter_key': 'release_filter',
        'action': 'release_filter',
        'name_format': '{}',
        'icon': 'discover',
    },
    'with_sort': {
        'label': 'Sort By',
        'filter_key': 'sort_by',
        'action': 'sort',
        'name_format': '{}',
        'icon': 'lists',
    },
    'with_origin_country': {
        'label': 'Origin Country',
        'filter_key': 'with_origin_country',
        'action': 'countries',
        'name_format': '{}',
        'icon': 'discover',
    },
    'with_language': {
        'label': 'UI Language',
        'filter_key': 'language',
        'action': 'ui_language',
        'name_format': 'UI: {}',
        'icon': 'discover',
    },
    'add_to_library': {
        'label': 'Add to Library',
        'filter_key': 'add_to_library',
        'action': 'library',
        'name_format': 'Add to Library',
        'icon': 'lists',
    },
}

_EXCLUSIVE_PAIRS = {
    'with_genres': 'without_genres',
    'without_genres': 'with_genres',
    'with_certification': 'with_certification_and_lower',
    'with_certification_and_lower': 'with_certification',
    'with_networks': 'with_provider',
    'with_provider': 'with_networks',
}


def _normalize_sort_id(raw_value):
    return str(raw_value or '').lstrip('&').removeprefix('sort_by=')


class ExternalIndexerDialog(BaseDialog):
    """Filter-based dialog for creating and editing Orac external (TMDb discover) indexes."""

    def __init__(
        self,
        xml_filename,
        media_type='movie',
        is_edit=False,
        index_name='',
        parameters=None,
        add_to_library=False,
        stored_media_type='',
    ):
        super().__init__(xml_filename)
        raw_type = str(media_type or 'movie').lower()
        self.media_type = 'tvshow' if raw_type in ('tv', 'tvshow', 'show') else 'movie'
        self.stored_media_type = stored_media_type or self.media_type
        self.is_edit = bool(is_edit)
        self.index_name = index_name or ''
        self.status_label = ''
        self._values = {}
        self._display = {}
        self._extra_params = {}
        self._provider_cache = None

        if self.media_type == 'movie':
            self.discover_items = {**DISCOVER_ITEMS_MOVIES, **DISCOVER_ITEMS_SHARED}
        else:
            self.discover_items = {**DISCOVER_ITEMS_TVSHOWS, **DISCOVER_ITEMS_SHARED}

        self.setProperty('media_type_label', 'MOVIES' if self.media_type == 'movie' else 'TV SHOWS')
        self._init_attributes(parameters, add_to_library)

    def _genres_for_media(self):
        return MOVIE_GENRES if self.media_type == 'movie' else TVSHOW_GENRES

    def _sorts_for_media(self):
        return MOVIE_SORTS if self.media_type == 'movie' else TVSHOW_SORTS

    def _get_watch_providers(self):
        if self._provider_cache is not None:
            return self._provider_cache
        api_media = 'movie' if self.media_type == 'movie' else 'tv'
        providers = []
        try:
            providers = get_orac_client().get_watch_providers(media_type=api_media) or []
        except OracClientError:
            providers = []
        if not providers:
            providers = WATCH_PROVIDERS_MOVIES if self.media_type == 'movie' else WATCH_PROVIDERS_TVSHOWS
        self._provider_cache = providers
        return providers

    def _lookup_display_names(self, raw_value, catalog, sep='|'):
        by_id = {str(entry['id']): entry['name'] for entry in catalog}
        return sep.join(by_id.get(token.strip(), token.strip()) for token in str(raw_value).split(sep) if token.strip())

    def _format_display_value(self, key, raw_value):
        if key in ('with_genres', 'without_genres'):
            return self._lookup_display_names(raw_value, self._genres_for_media(), '|')
        if key == 'with_original_language':
            return self._lookup_display_names(raw_value, LANGUAGES, '|')
        if key == 'with_provider':
            return self._lookup_display_names(raw_value, self._get_watch_providers(), '|')
        if key == 'with_networks':
            return self._lookup_display_names(raw_value, NETWORKS, '|')
        if key == 'with_status':
            return self._lookup_display_names(raw_value, STATUS_TVSHOWS, '|')
        if key == 'with_certification_and_lower':
            return f'{raw_value} and lower'
        if key == 'with_sort':
            clean = _normalize_sort_id(raw_value)
            return next((s['name'] for s in self._sorts_for_media() if s['id'] == clean), clean)
        if key == 'with_origin_country':
            return next((r['name'] for r in REGIONS if str(r['id']) == str(raw_value)), str(raw_value))
        if key == 'with_language':
            return next((lang['name'] for lang in UI_LANGUAGES if str(lang['id']) == str(raw_value)), str(raw_value))
        if key == 'with_lists':
            return ', '.join(part.strip().split('|')[-1] for part in str(raw_value).split(',') if part.strip())
        if key == 'with_adult':
            return 'True' if str(raw_value).lower() == 'true' else ''
        if key == 'add_to_library':
            return 'True' if str(raw_value).lower() in ('true', '1') else ''
        if key == 'release_filter':
            return self._lookup_display_names(raw_value, MOVIE_RELEASE_FILTERS, '|')
        if key == 'with_rating_votes' and str(raw_value).strip() == '0':
            return '0 (No minimum)'
        return str(raw_value)

    def _init_attributes(self, parameters, add_to_library=False):
        for key in self.discover_items:
            self._values[key] = ''
            self._display[key] = ''

        if not self.is_edit:
            default_votes = DEFAULT_MOVIE_MIN_VOTES if self.media_type == 'movie' else DEFAULT_TV_MIN_VOTES
            self._values['with_rating_votes'] = default_votes
            self._display['with_rating_votes'] = default_votes
            self._values['release_filter'] = 'exclude_unreleased'
            self._display['release_filter'] = 'Exclude Unreleased'
            self._update_status()
            return

        if isinstance(parameters, str):
            try:
                params = json.loads(parameters) or {}
            except (ValueError, TypeError):
                params = {}
        elif isinstance(parameters, dict):
            params = dict(parameters)
        else:
            params = {}

        if add_to_library in (True, 'True', 'true', 1, '1'):
            params['add_to_library'] = 'True'

        known_filter_keys = {spec['filter_key'] for spec in self.discover_items.values()}
        known_filter_keys.add('certification_country')
        for pkey, pval in params.items():
            if pkey not in known_filter_keys and pval not in (None, ''):
                self._extra_params[pkey] = pval

        for key, spec in self.discover_items.items():
            filter_key = spec['filter_key']
            if filter_key not in params or params[filter_key] in (None, ''):
                continue
            raw_val = params[filter_key]
            val_str = '|'.join(str(x) for x in raw_val) if isinstance(raw_val, list) else str(raw_val)
            if key == 'with_sort':
                val_str = _normalize_sort_id(val_str)
            elif key == 'with_adult':
                val_str = 'true' if val_str.lower() == 'true' else ''
            elif key == 'add_to_library':
                val_str = 'True' if val_str.lower() in ('true', '1') else ''
            self._values[key] = val_str
            self._display[key] = self._format_display_value(key, val_str) if val_str else ''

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
            chosen = self.discover_items.get(key)
            if not chosen:
                return

            current_display = self._display.get(key, '')
            if current_display and key not in ('with_adult', 'add_to_library'):
                should_clear = dialog_confirm(
                    'External Index',
                    f'Value of [B]{current_display}[/B] already exists.\nClear or change it?',
                    nolabel='Change',
                    yeslabel='Clear',
                )
                if should_clear:
                    self._set_filter(key, '', '', list_item)
                    if key in _EXCLUSIVE_PAIRS:
                        self.refresh_menu()
                    self._update_status()
                    return

            action = chosen['action']
            handler = getattr(self, f'_pick_{action}', None)
            if handler is not None:
                handler(key, chosen, list_item)

            self._update_status()
        except Exception as exc:
            logger('ExternalIndexer', f'Filter selection error: {exc}')

    def _apply_exclusivity_and_refresh(self, key):
        opposite = _EXCLUSIVE_PAIRS.get(key)
        if not opposite:
            return
        if self._values.get(opposite):
            self._set_filter(opposite, '', '')
        self.refresh_menu()

    def _pick_date(self, key, chosen, list_item):
        current_display = self._display.get(key, '')
        value = dialog_input(chosen['label'], default=current_display)
        if not value:
            return
        final_date = validate_date_filter(value)
        if not final_date:
            dialog_ok('External Index', 'Invalid format. Use YYYY-MM-DD or T+/-X (e.g., T-7, T+30 up to 365 days).')
            return
        self._set_filter(key, final_date, final_date, list_item)

    def _pick_genres(self, key, chosen, list_item):
        genres = self._genres_for_media()
        current_ids = [s.strip() for s in self._values[key].split('|') if s.strip()]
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
        self._apply_exclusivity_and_refresh(key)

    def _pick_languages(self, key, chosen, list_item):
        current_ids = [s.strip() for s in self._values[key].split('|') if s.strip()]
        preselect = [i for i, lang in enumerate(LANGUAGES) if lang['id'] in current_ids]
        indices = dialog_multiselect(chosen['label'], [lang['name'] for lang in LANGUAGES], preselect=preselect)
        if indices is None:
            return
        if not indices:
            self._set_filter(key, '', '', list_item)
            return
        picked = [LANGUAGES[i] for i in indices]
        self._set_filter(key, '|'.join(x['id'] for x in picked), '|'.join(x['name'] for x in picked), list_item)

    def _pick_lists(self, key, chosen, list_item):
        try:
            all_lists = get_orac_client().get_lists({
                'name': 'my_lists',
                'item_type': 'all',
                'exclude_empty': 'false',
            }) or []
        except OracClientError as exc:
            dialog_ok('External Index', f'Failed to fetch lists: {exc}')
            return
        dialog_list = [
            {
                'name': item.get('name') or item.get('slug') or 'Unnamed',
                'id': f"{item.get('user', '')}|{item.get('slug', '')}",
            }
            for item in all_lists
        ]
        if not dialog_list:
            dialog_ok('External Index', 'No lists found.')
            return
        current_ids = [s.strip() for s in self._values[key].split(',') if s.strip()]
        preselect = [i for i, item in enumerate(dialog_list) if item['id'] in current_ids]
        indices = dialog_multiselect(chosen['label'], [item['name'] for item in dialog_list], preselect=preselect)
        if indices is None:
            return
        picked = [dialog_list[i] for i in indices]
        ids_str = ','.join(item['id'] for item in picked)
        names_str = ', '.join(item['name'] for item in picked)
        self._set_filter(key, ids_str, names_str, list_item)

    def _pick_ui_language(self, key, chosen, list_item):
        idx = dialog_select(chosen['label'], [lang['name'] for lang in UI_LANGUAGES])
        if idx < 0:
            return
        picked = UI_LANGUAGES[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)

    def _pick_library(self, key, chosen, list_item):
        if self._values.get(key):
            self._set_filter(key, '', '', list_item)
        else:
            self._set_filter(key, 'True', 'True', list_item)

    def _pick_adult(self, key, chosen, list_item):
        if self._values.get(key):
            self._set_filter(key, '', '', list_item)
        else:
            self._set_filter(key, 'true', 'True', list_item)

    def _pick_keywords(self, key, chosen, list_item):
        keyword = dialog_input(chosen['label']).strip()
        if not keyword:
            return
        try:
            res = get_orac_client().get_tmdb_keywords({'item_type': self.media_type, 'keyword': keyword}) or {}
        except OracClientError as exc:
            dialog_ok('External Index', f'Failed to fetch keywords: {exc}')
            return
        keywords_list = res.get('keywords', []) if isinstance(res, dict) and res.get('success') else []
        if not keywords_list:
            dialog_ok('External Index', 'No matching keywords found.')
            return
        indices = dialog_multiselect(chosen['label'], [str(kw) for kw in keywords_list])
        if indices is None:
            return
        picked = [str(keywords_list[i]) for i in indices]
        self._set_filter(key, ','.join(picked), ', '.join(picked), list_item)

    def _pick_provider(self, key, chosen, list_item):
        providers = self._get_watch_providers()
        if not providers:
            dialog_ok('External Index', 'No providers available.')
            return
        current_ids = [s.strip() for s in self._values[key].split('|') if s.strip()]
        preselect = [i for i, p in enumerate(providers) if str(p['id']) in current_ids]
        indices = dialog_multiselect(chosen['label'], [p['name'] for p in providers], preselect=preselect)
        if indices is None:
            return
        if not indices:
            self._set_filter(key, '', '', list_item)
            self.refresh_menu()
            return
        picked = [providers[i] for i in indices]
        self._set_filter(key, '|'.join(str(p['id']) for p in picked), '|'.join(p['name'] for p in picked), list_item)
        self._apply_exclusivity_and_refresh(key)

    def _pick_ratings(self, key, chosen, list_item):
        ratings = [{'name': str(float(i)), 'id': str(i)} for i in range(1, 11)]
        idx = dialog_select(chosen['label'], [r['name'] for r in ratings])
        if idx < 0:
            return
        picked = ratings[idx]
        self._set_filter(key, picked['id'], picked['name'], list_item)

    def _pick_votes(self, key, chosen, list_item):
        votes = (
            [{'name': '0 (No minimum)', 'id': '0'}, {'name': '10', 'id': '10'}, {'name': '25', 'id': '25'}]
            + [{'name': str(i), 'id': str(i)} for i in range(50, 1001, 50)]
            + [{'name': '1500', 'id': '1500'}, {'name': '2000', 'id': '2000'}]
        )
        idx = dialog_select(chosen['label'], [v['name'] for v in votes])
        if idx < 0:
            return
        picked = votes[idx]
        self._set_filter(key, picked['id'], picked['name'], list_item)

    def _pick_release_filter(self, key, chosen, list_item):
        options = MOVIE_RELEASE_FILTERS if self.media_type == 'movie' else TV_RELEASE_FILTERS
        idx = dialog_select(chosen['label'], [opt['name'] for opt in options])
        if idx < 0:
            return
        picked = options[idx]
        self._set_filter(key, picked['id'], picked['name'], list_item)

    def _pick_sort(self, key, chosen, list_item):
        sorts = self._sorts_for_media()
        idx = dialog_select(chosen['label'], [s['name'] for s in sorts])
        if idx < 0:
            return
        picked = sorts[idx]
        self._set_filter(key, picked['id'], picked['name'], list_item)

    def _pick_countries(self, key, chosen, list_item):
        idx = dialog_select(chosen['label'], [r['name'] for r in REGIONS])
        if idx < 0:
            return
        picked = REGIONS[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)

    def _pick_networks(self, key, chosen, list_item):
        idx = dialog_select(chosen['label'], [n['name'] for n in NETWORKS])
        if idx < 0:
            return
        picked = NETWORKS[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)
        self._apply_exclusivity_and_refresh(key)

    def _pick_status(self, key, chosen, list_item):
        idx = dialog_select(chosen['label'], [s['name'] for s in STATUS_TVSHOWS])
        if idx < 0:
            return
        picked = STATUS_TVSHOWS[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)

    def _pick_certifications(self, key, chosen, list_item):
        idx = dialog_select(chosen['label'], [c['name'] for c in MOVIE_CERTIFICATIONS])
        if idx < 0:
            return
        picked = MOVIE_CERTIFICATIONS[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)
        self._apply_exclusivity_and_refresh(key)

    def _pick_certification_and_lowers(self, key, chosen, list_item):
        options = [
            {'name': f"{c['name']} and lower", 'id': c['id']}
            for c in MOVIE_CERTIFICATIONS
            if c['id'] != 'G'
        ]
        idx = dialog_select(chosen['label'], [opt['name'] for opt in options])
        if idx < 0:
            return
        picked = options[idx]
        self._set_filter(key, str(picked['id']), str(picked['name']), list_item)
        self._apply_exclusivity_and_refresh(key)

    def _pick_casts(self, key, chosen, list_item):
        search_name = dialog_input(chosen['label']).strip()
        if not search_name:
            return
        try:
            data = get_orac_client().search_person(search_name) or {}
        except OracClientError as exc:
            dialog_ok('External Index', f'Person search failed: {exc}')
            return
        results = data.get('results') or []
        if not results:
            dialog_ok('External Index', 'No matching people found.')
            return

        if len(results) == 1:
            choice = results[0]
        else:
            dialog_rows = []
            for person in results:
                known_for = [
                    item.get('title') or item.get('name')
                    for item in (person.get('known_for') or [])
                    if item.get('title') or item.get('name')
                ]
                profile_path = person.get('profile_path')
                icon = f'https://image.tmdb.org/t/p/h632{profile_path}' if profile_path else 'genre_family'
                dialog_rows.append({
                    'label': person.get('name') or 'Unknown',
                    'label2': ', '.join(known_for),
                    'icon': icon,
                })
            idx = dialog_select_items(chosen['label'], dialog_rows)
            if idx < 0:
                return
            choice = results[idx]

        self._set_filter(key, str(choice['id']), choice.get('name') or str(choice['id']), list_item)

    def build_parameters(self):
        filter_dict = dict(self._extra_params)
        for key, spec in self.discover_items.items():
            if key == 'add_to_library':
                continue
            val = self._values.get(key)
            if val:
                filter_dict[spec['filter_key']] = val

        if self._values.get('with_certification') or self._values.get('with_certification_and_lower'):
            filter_dict['certification_country'] = 'US'
        else:
            filter_dict.pop('certification_country', None)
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
            'item_type': self.stored_media_type if self.is_edit else self.media_type,
            'label': label,
            'parameters': self.build_parameters(),
            'add_to_library': self._values.get('add_to_library') == 'True',
        }
        if self.is_edit and self.index_name:
            payload['original_label'] = self.index_name

        try:
            res = get_orac_client().add_external_index(payload) or {}
            if res.get('status') == 'success' or res.get('success'):
                notification(f'External index "{label}" saved.')
            else:
                notification('Failed to save external index.')
        except OracClientError as exc:
            logger('ExternalIndexer', f'Save failed: {exc}')
            notification(f'Failed to save external index: {exc}')

        self.close()
        self.sleep(300)
        container_refresh()

    def _should_hide_key(self, key):
        if key == 'with_genres' and self._display.get('without_genres'):
            return True
        if key == 'without_genres' and self._display.get('with_genres'):
            return True
        if key == 'with_certification' and self._values.get('with_certification_and_lower'):
            return True
        if key == 'with_certification_and_lower' and self._values.get('with_certification'):
            return True
        if self.media_type == 'tvshow':
            if key == 'with_networks' and self._values.get('with_provider'):
                return True
            if key == 'with_provider' and self._values.get('with_networks'):
                return True
        return False

    def make_menu(self):
        items = []
        for key, spec in self.discover_items.items():
            if self._should_hide_key(key):
                continue
            listitem = self.make_listitem()
            listitem.setProperty('label1', spec['label'])
            listitem.setProperty('label2', self._display.get(key) or '')
            listitem.setProperty('icon', get_icon(spec['icon']))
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
        active = any(bool(self._values.get(k)) for k in self.discover_items)
        self.setProperty('active_attributes', 'true' if active else 'false')
        if not active:
            self.status_label = ''
            self.setProperty('list_label', '')
            self.setProperty('url_label', '')
            return

        prefix = 'MOVIES' if self.media_type == 'movie' else 'TV SHOWS'
        parts = [prefix]
        for key, spec in self.discover_items.items():
            display = self._display.get(key)
            if not display:
                continue
            if key in ('with_adult', 'add_to_library'):
                parts.append(spec['name_format'])
            else:
                parts.append(spec['name_format'].format(display))
        self.status_label = ' | '.join(parts)
        self.setProperty('list_label', self.index_name if self.is_edit and self.index_name else self.status_label)
        params = self.build_parameters()
        self.setProperty('url_label', json.dumps(params) if params else '')


def open_external_indexer_dialog(params):
    """Opens the filter-based External Indexer dialog."""
    dlg = ExternalIndexerDialog(
        'orac_indexer.xml',
        media_type=params.get('media_type', 'movie'),
        is_edit=params.get('is_edit') == 'true',
        index_name=params.get('index_name', ''),
        parameters=params.get('parameters', '{}'),
        add_to_library=params.get('add_to_library', False),
        stored_media_type=params.get('stored_media_type', ''),
    )
    dlg.run()
    del dlg
