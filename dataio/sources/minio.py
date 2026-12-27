"""A MinIO folder given by its console link, downloaded once into <cache>/minio/<bucket>/<folder>, with its flight's
side files that describe the images (which camera took them, what happened during each segment).

Credentials come only from the environment, never from code or config (as algo-investigation-tools flight_setup.py):
    MINIO_HANGAR_USER, MINIO_HANGAR_PASSWORD, MINIO_HANGAR_PORT (optional)   for the hangar server
    MINIO_LOCAL_USER,  MINIO_LOCAL_PASSWORD,  MINIO_LOCAL_PORT  (optional)   for any other server
"""
import base64
import os
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from dataio import poses

HOST_ALIASES = {"hangar.local": "10.10.20.240"}  # console names that do not resolve on every machine
HANGAR_HOSTS = {"10.10.20.240", "10.10.20.200"}
DEFAULT_PORT = "61101"  # the S3 API port; the link's own port is the web console's
# The company's flight folders: <company>/<site>/<field>/<date>/<unit>/<drone>/<flight>/<segment>/ (core/meta.py).
FLIGHT_LEVELS = 7
FLIGHT_FILES = ("systemConfig.json", "FLIGHT_ZONES.json")  # in the flight's folder: its devices (cameras included),
# and the zones the field was split into, one per drone
SEGMENT_FILES = ("TagDescription.txt", poses.SUFFIX)  # endings of files in a segment's folder: events tagged during it
# (e.g. an emergency landing), and where the drone was at each frame


class MinioSource:
    def __init__(self, path, cache, wanted):
        self.host, self.bucket, link_path = parse_link(path)
        s3 = client(self.host)
        self.folder = folder_of(s3, self.bucket, link_path)
        self.root = Path(cache) / "minio" / self.bucket / self.folder
        if not download(s3, self.bucket, self.folder, self.root, wanted):
            raise FileNotFoundError(f"no wanted files (check media / include) in {self.bucket}/{self.folder}")
        download_side_files(s3, self.bucket, self.folder, Path(cache) / "minio" / self.bucket)

    def describe(self, file):
        """Where a file came from: bucket and its path in the bucket."""
        return {"type": "minio", "bucket": self.bucket, "path": self.folder + Path(file).relative_to(self.root).as_posix()}


def matches(path):
    """A MinIO console link."""
    return path.startswith("http") and ("/browser/" in path or "/buckets/" in path)


def parse_link(link):
    """Host, bucket and path in the bucket ("", a folder or a file) of a console link in either style."""
    url = urlparse(link)
    host = HOST_ALIASES.get(url.hostname, url.hostname)
    if "/browser/" in url.path:
        bucket, _, folder = url.path.split("/browser/", 1)[1].partition("/")
        folder = unquote(folder)
    else:  # /buckets/<bucket>/browse/<base64 folder>
        parts = url.path.split("/buckets/", 1)[1].split("/")
        bucket, encoded = parts[0], parts[-1] if len(parts) > 2 else ""
        folder = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode() if encoded else ""
    return host, bucket, folder.strip("/")


def link_to(link, folder):
    """A console link, in link's style, to another folder of its bucket (e.g. a flight's folder from a video's link)."""
    url = urlparse(link)
    if "/browser/" in url.path:
        base = url.path.split("/browser/", 1)[0] + "/browser/" + url.path.split("/browser/", 1)[1].partition("/")[0]
        return url._replace(path=f"{base}/{quote(folder)}/").geturl()
    bucket = url.path.split("/buckets/", 1)[1].split("/")[0]
    encoded = base64.b64encode(f"{folder}/".encode()).decode().rstrip("=")  # as the console writes it, unpadded
    return url._replace(path=f"{url.path.split('/buckets/', 1)[0]}/buckets/{bucket}/browse/{encoded}").geturl()


def folder_of(s3, bucket, path):
    """The folder ("" or ending in /) a link points to: the path itself, or for a link to a file, its folder."""
    if not path:
        return ""
    if s3.list_objects_v2(Bucket=bucket, Prefix=path + "/", MaxKeys=1).get("KeyCount"):
        return path + "/"
    parent = path.rpartition("/")[0]
    return parent + "/" if parent else ""


def credentials(host):
    """User, password and port for this server, from the environment; names what is missing, never the values."""
    prefix = "MINIO_HANGAR" if host in HANGAR_HOSTS else "MINIO_LOCAL"
    user, password = os.environ.get(f"{prefix}_USER"), os.environ.get(f"{prefix}_PASSWORD")
    if not (user and password):
        raise ValueError(f"set {prefix}_USER and {prefix}_PASSWORD in the environment to read from {host}")
    return user, password, os.environ.get(f"{prefix}_PORT", DEFAULT_PORT)


def client(host):
    """An S3 client for the MinIO server."""
    import boto3
    from botocore.config import Config
    user, password, port = credentials(host)
    return boto3.client("s3", endpoint_url=f"http://{host}:{port}", aws_access_key_id=user,
                        aws_secret_access_key=password, config=Config(signature_version="s3v4"))


def download(s3, bucket, folder, root, wanted):
    """Copy the folder's wanted files under root, skipping those already there whole; returns how many it wants."""
    count = 0
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=folder):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            target = root / key[len(folder):]
            if not wanted(Path(key).name):
                continue
            count += 1
            if target.exists() and target.stat().st_size == obj["Size"]:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            s3.download_file(bucket, key, str(target))
    return count


def download_side_files(s3, bucket, folder, root):
    """The side files of the flights a folder is about, under root as in the bucket: of its own flight for a flight or
    one of its segments, of every flight in it for a folder above them (e.g. a drone's)."""
    above = "/".join(folder.split("/")[:FLIGHT_LEVELS]).rstrip("/") + "/"  # the flight's folder, or the folder itself
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=above.lstrip("/")):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            name, in_flight = Path(key).name, key.count("/") == FLIGHT_LEVELS  # directly in a flight's folder
            if (name in FLIGHT_FILES and in_flight) or (name.endswith(SEGMENT_FILES) and key.startswith(folder)):
                target = root / key
                if not (target.exists() and target.stat().st_size == obj["Size"]):
                    target.parent.mkdir(parents=True, exist_ok=True)
                    s3.download_file(bucket, key, str(target))


def create(path, cache, wanted):
    """The MinIO folder at path (a console link), its needed files downloaded."""
    return MinioSource(path, cache, wanted)
