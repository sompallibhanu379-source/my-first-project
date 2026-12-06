"""Convert RDD2022 Pascal VOC XML to a one-class pothole YOLO dataset."""

import argparse
import hashlib
import random
import shutil
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image

IMG_EXTS = {".jpg", ".jpeg", ".png"}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_voc(xml_path, width, height):
    root = ET.parse(xml_path).getroot()
    boxes = []

    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip().upper()
        if name not in {"POTHOLE", "D40"}:
            continue

        b = obj.find("bndbox")
        if b is None:
            continue

        try:
            xmin = float(b.findtext("xmin"))
            ymin = float(b.findtext("ymin"))
            xmax = float(b.findtext("xmax"))
            ymax = float(b.findtext("ymax"))
        except (TypeError, ValueError):
            continue

        xmin = max(0, min(width, xmin))
        xmax = max(0, min(width, xmax))
        ymin = max(0, min(height, ymin))
        ymax = max(0, min(height, ymax))

        if xmax <= xmin or ymax <= ymin:
            continue

        xc = ((xmin + xmax) / 2) / width
        yc = ((ymin + ymax) / 2) / height
        bw = (xmax - xmin) / width
        bh = (ymax - ymin) / height

        boxes.append(
            f"0 {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}"
        )

    return boxes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument(
        "--output",
        default="data/processed/rdd2022_pothole"
    )
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--train", type=float, default=0.70)
    ap.add_argument("--val", type=float, default=0.15)

    args = ap.parse_args()

    source = Path(args.source)
    out = Path(args.output)

    if not source.exists():
        raise SystemExit(f"Source folder not found: {source}")

    image_dir = source / "images"
    annotation_dir = source / "annotations"

    if not image_dir.exists() or not annotation_dir.exists():
        raise SystemExit(
            "Expected separate 'images' and 'annotations' folders."
        )

    xmls = list(annotation_dir.rglob("*.xml"))

    if not xmls:
        raise SystemExit("No XML annotation files found.")

    pairs = []
    seen = set()
    no_image = 0

    for xp in xmls:
        stem = xp.stem

        candidates = [
            p for p in image_dir.rglob(stem + ".*")
            if p.suffix.lower() in IMG_EXTS
        ]

        if not candidates:
            no_image += 1
            continue

        ip = candidates[0]

        try:
            digest = sha(ip)

            if digest in seen:
                continue

            seen.add(digest)

            with Image.open(ip) as im:
                w, h = im.size

            labels = parse_voc(xp, w, h)
            pairs.append((ip, xp, labels))

        except Exception as e:
            print(f"Skipping {ip}: {e}")

    if len(pairs) < 10:
        raise SystemExit(
            f"Only {len(pairs)} usable image/XML pairs found."
        )

    rng = random.Random(args.seed)
    rng.shuffle(pairs)

    n = len(pairs)
    ntrain = int(n * args.train)
    nval = int(n * args.val)

    splits = {
        "train": pairs[:ntrain],
        "val": pairs[ntrain:ntrain + nval],
        "test": pairs[ntrain + nval:]
    }

    for split, items in splits.items():
        (out / "images" / split).mkdir(
            parents=True, exist_ok=True
        )
        (out / "labels" / split).mkdir(
            parents=True, exist_ok=True
        )

        for idx, (ip, xp, labels) in enumerate(items):
            name = f"{split}_{idx:06d}{ip.suffix.lower()}"

            shutil.copy2(ip, out / "images" / split / name)

            label_path = (
                out / "labels" / split /
                (Path(name).stem + ".txt")
            )

            label_path.write_text(
                "\n".join(labels),
                encoding="utf-8"
            )

    yaml = f"""path: {out.resolve().as_posix()}
train: images/train
val: images/val
test: images/test
names:
  0: pothole
"""

    (out / "data.yaml").write_text(yaml, encoding="utf-8")

    print(f"Prepared {n} unique annotated images")

    for k, v in splits.items():
        positive = sum(bool(x[2]) for x in v)
        print(
            f"{k}: {len(v)} images; "
            f"{positive} with pothole; "
            f"{len(v) - positive} background"
        )

    print(f"XML entries without matching image: {no_image}")
    print(f"Dataset YAML: {out / 'data.yaml'}")


if __name__ == "__main__":
    main()
