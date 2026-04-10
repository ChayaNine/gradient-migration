import os
import os.path as osp
import json
import pickle
from typing import Optional, Union
from . import logger

from app.utils.external_services import get_firebase_services
from functools import lru_cache


def load_md(file_path: str) -> str:
    """
    Load a markdown (.md) file and return its content as a string.

    :param file_path: Path to the markdown file.
    :return: Content of the markdown file as a string.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return file.read()


def save_md(file_path: str, content: str) -> None:
    """
    Save a string content to a markdown (.md) file.

    :param file_path: Path to the markdown file.
    :param content: Content to write into the markdown file.
    """
    with open(file_path, "w", encoding="utf-8") as file:
        file.write(content)


def load_json(
    file_path: str, default: Optional[Union[dict, list]] = None
) -> Optional[Union[dict, list]]:
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return default
    except json.JSONDecodeError:
        print(f"Error decoding JSON from file: {file_path}")
        return default
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return default


def save_json(file_path: str, data: Union[dict, list]) -> bool:
    try:
        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=4)
        return True
    except Exception as e:
        print(f"An error occurred while saving JSON to file: {file_path}. Error: {e}")
        return False


def load_txt(file_path: str, default: Optional[str] = None) -> Optional[str]:
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return file.read()
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return default
    except Exception as e:
        print(f"An error occurred while loading text file: {e}")
        return default


def save_txt(file_path: str, data: str) -> bool:
    try:
        with open(file_path, "w", encoding="utf-8") as file:
            file.write(data)
        return True
    except Exception as e:
        print(f"An error occurred while saving text file: {e}")
        return False


def load_pickle(file_path: str):
    try:
        with open(file_path, "rb") as file:
            return pickle.load(file)
    except FileNotFoundError:
        logger.warning(f"File not found: {file_path}")
        return None
    except Exception as e:
        logger.error(f"An error occurred while loading pickle file: {e}")
        return None


def save_pickle(file_path: str, data) -> bool:
    try:
        with open(file_path, "wb") as file:
            pickle.dump(data, file)
        return True
    except Exception as e:
        print(f"An error occurred while saving pickle file: {e}")
        return False

def download_file(file_path: str, default=None):
    fb = get_firebase_services()
    fb.download_file(file_path, file_path)

    directory = osp.dirname(file_path)
    if not osp.exists(directory):
        os.makedirs(directory)

    if file_path.endswith(".pkl"):
        return load_pickle(file_path)
    elif file_path.endswith(".txt"):
        return load_txt(file_path)
    elif file_path.endswith(".json"):
        return load_json(file_path)
    else:
        return default

def save_file(data, file_path: str):
    """
    Save a file.
    """
    directory = osp.dirname(file_path)
    if not osp.exists(directory):
        os.makedirs(directory)

    if file_path.endswith(".pkl"):
        save_pickle(file_path, data)
    elif file_path.endswith(".txt"):
        save_txt(file_path, data)
    elif file_path.endswith(".json"):
        save_json(file_path, data)
    fb = get_firebase_services()
    fb.upload_file(file_path, file_path)