import logging
import sys

logging.basicConfig(
    #filename = 'example.log',
    encoding = 'utf-8',
    level    = logging.DEBUG,
    format   = '%(levelname)s:%(message)s'
#    handler=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)