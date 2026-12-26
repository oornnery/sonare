"""macOS: asks for the microphone before the first call.

Without the permission macOS opens the microphone and gives silence, with no error, so the other
side would hear nothing. The system asks once and then remembers the answer.
"""

from __future__ import annotations

import importlib
import logging
from typing import Any

log = logging.getLogger(__name__)
FRAMEWORK = '/System/Library/Frameworks/AVFoundation.framework'
AUDIO = 'soun'  # AVMediaTypeAudio
NOT_ASKED, ALLOWED = 0, 3  # AVAuthorizationStatus; 1 is restricted and 2 is denied


def _devices() -> Any:
    """`AVCaptureDevice`, through the PyObjC that pywebview brings."""
    objc: Any = importlib.import_module('objc')
    answer = {'retval': {'type': b'v'}, 'arguments': {0: {'type': b'^v'}, 1: {'type': b'Z'}}}
    objc.registerMetaDataForSelector(
        b'AVCaptureDevice',
        b'requestAccessForMediaType:completionHandler:',
        {'arguments': {3: {'callable': answer}}},
    )
    objc.loadBundle('AVFoundation', {}, bundle_path=FRAMEWORK)
    return objc.lookUpClass('AVCaptureDevice')


def status() -> int:
    return int(_devices().authorizationStatusForMediaType_(AUDIO))


def _answered(allowed: bool) -> None:
    if allowed:
        log.info('microphone allowed')
    else:
        log.warning(
            'microphone not allowed: calls send silence. '
            'Turn Sonare on in System Settings > Privacy & Security > Microphone'
        )


def ask() -> None:
    """Shows the question of the system, or logs the answer it already has."""
    try:
        now = status()
        if now == NOT_ASKED:
            _devices().requestAccessForMediaType_completionHandler_(AUDIO, _answered)
        else:
            _answered(now == ALLOWED)
    except Exception as exc:  # PyObjC has its own errors; a call may still work
        log.warning('microphone permission not read: %s', exc)
