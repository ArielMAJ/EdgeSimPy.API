"""
Application's and its environment's configuration.
"""

import os


class Config:
    """Base configuration."""

    ENVIRONMENT = os.getenv("ENVIRONMENT", "DEV")
    DEBUG = ENVIRONMENT == "DEV"
    TESTING = ENVIRONMENT == "TEST"

    HOST = os.getenv("APPLICATION_HOST", "127.0.0.1")
    PORT = int(os.getenv("APPLICATION_PORT", "3000"))
    WORKERS_COUNT = int(os.getenv("WORKERS_COUNT", "1"))
    RELOAD = os.getenv("RELOAD", "false").lower() == "true"
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    ENABLE_DOCS = os.getenv("ENABLE_DOCS", "false").lower() == "true"

    LOGGER_API_URL: str = os.getenv("LOGGER_API_URL")
    LOGGER_API_KEY: str = os.getenv("LOGGER_API_KEY")
    LOGGER_BYPASS_SECRET: str = os.getenv("LOGGER_BYPASS_SECRET", "")
    """
    Opens Vercel's Deployment Protection of the other service, which refuses everyone
    without it. Only needed on Vercel.
    """

    API_KEY: str = os.getenv("API_KEY")
    """Key other services must send to use this one."""

    STORAGE_HOSTS: list[str] = [
        host.strip()
        for host in os.getenv(
            "STORAGE_HOSTS", "vercel.com,*.blob.vercel-storage.com"
        ).split(",")
        if host.strip()
    ]
    """Hosts simulation files may be downloaded from and uploaded to."""

    MAX_CONCURRENT_RUNS = int(os.getenv("MAX_CONCURRENT_RUNS", "4"))
    RUN_TIMEOUT_SECONDS = int(os.getenv("RUN_TIMEOUT_SECONDS", "270"))
    MAX_INPUT_BYTES = int(os.getenv("MAX_INPUT_BYTES", str(50 * 1024 * 1024)))

    MAX_OUTPUT_BYTES = int(os.getenv("MAX_OUTPUT_BYTES", str(200 * 1024 * 1024)))
    """The results of a run of someone's algorithm, before they are compressed."""

    SANDBOX_URL: str = os.getenv("SANDBOX_URL", "")
    SANDBOX: str = os.getenv("SANDBOX") or (
        "vercel" if os.getenv("VERCEL") else "service" if SANDBOX_URL else "none"
    )
    """
    Where the algorithms of people run: `vercel`, a virtual machine for each run,
    `service`, the container in SANDBOX_URL, or `none`, which refuses them.
    """

    WAIT_FOR_RUNS = (
        os.getenv("WAIT_FOR_RUNS", "true" if os.getenv("VERCEL") else "false").lower()
        == "true"
    )
    """
    Whether to answer only after the run finishes. Needed on Vercel, which freezes a
    function as soon as it answers.
    """
