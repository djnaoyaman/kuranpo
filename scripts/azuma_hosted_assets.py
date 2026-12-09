"""Validate episode image records for the separately hosted illustration library."""

from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re


ASSET_BASE = re.compile(
    r"https://djnaoyaman\.github\.io/kuranpo-azumakagami-images(?:-[0-9]{1,3})?/"
)


@dataclass(frozen=True)
class HostedAsset:
    url: str
    path: str
    sha256: str
    bytes: int
    width: int
    height: int
    mime: str


@dataclass(frozen=True)
class HostedImages:
    illustration: HostedAsset
    share_card: HostedAsset


def share_card_name(stem, image, focus_y):
    digest = hashlib.sha256(f"1200x630-jpeg86-v1:{focus_y}:".encode() + image).hexdigest()[:12]
    return f"{stem}-{digest}.jpg"


def encode_share_card(illustration, target, focus_y):
    from PIL import Image, ImageOps

    with Image.open(illustration) as image:
        cropped = ImageOps.fit(image.convert("RGB"), (1200, 630), Image.Resampling.LANCZOS, centering=(0.5, focus_y))
        cropped.save(target, format="JPEG", quality=86, optimize=True)


def parse_asset(data, base, path_pattern, mime):
    fields = {"path", "sha256", "bytes", "width", "height", "mime"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("画像の配信記録に必要な項目がありません")
    path, checksum = data["path"], data["sha256"]
    if (not isinstance(path, str) or not re.fullmatch(path_pattern, path)
        or not isinstance(checksum, str) or not re.fullmatch(r"[0-9a-f]{64}", checksum)
        or data["mime"] != mime):
        raise ValueError("画像の配信パス・SHA-256・形式が不正")
    if any(type(data[key]) is not int or data[key] <= 0 for key in ("bytes", "width", "height")):
        raise ValueError("画像サイズと寸法には正の整数が必要です")
    return HostedAsset(base + path, path, checksum, data["bytes"], data["width"], data["height"], mime)


def parse_hosted_images(record, number):
    if not isinstance(record, dict) or set(record) != {"asset_base", "illustration", "share_card"}:
        raise ValueError(f"第{number}話: 外部配信の記録が不正")
    base = record["asset_base"]
    if not isinstance(base, str) or not ASSET_BASE.fullmatch(base):
        raise ValueError(f"第{number}話: 設定済みの画像配信先を指定してください")
    stem = f"{number:03d}"
    illustration = parse_asset(
        record["illustration"], base, rf"episodes/{stem}-[a-z0-9-]+-[0-9a-f]{{12}}\.webp", "image/webp",
    )
    share_card = parse_asset(record["share_card"], base, rf"cards/{stem}-[0-9a-f]{{12}}\.jpg", "image/jpeg")
    if not illustration.path.endswith("-" + illustration.sha256[:12] + ".webp"):
        raise ValueError(f"第{number}話: 挿絵のファイル名とSHA-256が不一致")
    if min(illustration.width, illustration.height) < 600 or (share_card.width, share_card.height) != (1200, 630):
        raise ValueError(f"第{number}話: 挿絵・共有画像の寸法が不正")
    return HostedImages(illustration, share_card)


def get_hosted_images(entry, number):
    if "hosted_images" not in entry:
        return None
    return parse_hosted_images(entry["hosted_images"], number)


def _verified_payload(root, asset):
    from PIL import Image

    path = root / asset.path
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"隔離された画像ファイルが必要です: {asset.path}")
    payload = path.read_bytes()
    if len(payload) != asset.bytes or hashlib.sha256(payload).hexdigest() != asset.sha256:
        raise ValueError(f"隔離された画像と配信記録が不一致: {asset.path}")
    with Image.open(BytesIO(payload)) as image:
        if Image.MIME.get(image.format) != asset.mime or image.size != (asset.width, asset.height):
            raise ValueError(f"配信画像の形式または寸法が不一致: {asset.path}")
        image.load()
    return payload


def load_release_assets(manifest, episodes, book):
    """Bind the prepared image pairs to the exact batch and its reviewed files."""
    data = json.loads(manifest.read_text())
    if (not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1
        or data.get("episodes") != [episodes[0]["number"], episodes[-1]["number"]]
        or not isinstance(data.get("images"), list) or len(data["images"]) != 2 * len(episodes)):
        raise ValueError("配信用画像台帳の版または話数範囲が不一致")
    records = {}
    for row in data["images"]:
        path = row.get("path") if isinstance(row, dict) else None
        match = re.fullmatch(r"(episodes|cards)/([0-9]+)-[^/]+", path) if isinstance(path, str) else None
        if not match:
            raise ValueError("配信用画像台帳の画像パスが不正")
        kind, number = ("illustration" if match[1] == "episodes" else "share_card"), int(match[2])
        record = records.setdefault(number, {"asset_base": data.get("asset_base")})
        if kind in record:
            raise ValueError(f"第{number}話: 同じ種類の配信画像が重複")
        record[kind] = row

    if set(records) != {episode["number"] for episode in episodes}:
        raise ValueError("配信用画像台帳の話数が不一致")
    root = manifest.resolve(strict=True).parent
    for episode in episodes:
        number = episode["number"]
        files = parse_hosted_images(records[number], number)
        source_name = episode["image"]["file"]
        if (Path(source_name).name != source_name
            or files.illustration.path != f"episodes/{Path(source_name).stem}-{files.illustration.sha256[:12]}.webp"):
            raise ValueError(f"第{number}話: 承認された本文挿絵のファイル名が不一致")
        payload = _verified_payload(root, files.illustration)
        if payload != (book / source_name).read_bytes():
            raise ValueError(f"第{number}話: 承認された本文挿絵と配信用画像が不一致")
        focus_y = episode["image"].get("focus_y", 0.5)
        card_name = share_card_name(f"{number:03d}", payload, focus_y)
        if not 0 <= focus_y <= 1 or files.share_card.path != "cards/" + card_name:
            raise ValueError(f"第{number}話: 承認稿の共有画像名・構図が不一致")
        card = _verified_payload(root, files.share_card)
        # Validate against the same encoder used by the conventional build.
        expected = BytesIO()
        encode_share_card(BytesIO(payload), expected, focus_y)
        if card != expected.getvalue():
            raise ValueError(f"第{number}話: 生成された共有画像と配信用画像が不一致")
    return records
