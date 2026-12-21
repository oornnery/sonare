import logging
import os

from sonare.app import main

main()
# A native thread (PJSIP, the tray) must not keep a closed app alive: everything is already saved.
logging.shutdown()
os._exit(0)
