from fnmatch import fnmatch

from pydantic import HttpUrl

from src.configs.env import Config


def validate_storage_url(url: HttpUrl) -> HttpUrl:
    """
    Only the file storage may be reached, so nobody can use the simulator to fetch
    addresses from the internal network.
    """
    if not any(fnmatch(url.host or "", host) for host in Config.STORAGE_HOSTS):
        raise ValueError(f"'{url.host}' is not an allowed file storage host")
    return url
