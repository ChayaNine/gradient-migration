import re
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def to_camel(string: str) -> str:
    return re.sub(r"_([a-z])", lambda match: match.group(1).upper(), string)