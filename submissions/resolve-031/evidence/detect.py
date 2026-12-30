"""Single-thread CPU, no remote code. Emits class detections, not pictures."""
from collections import defaultdict
from hashlib import file_digest
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image
import torch
from torchvision.models.detection import ssdlite320_mobilenet_v3_large, SSDLite320_MobileNet_V3_Large_Weights


def check(path, sha):
    with path.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError(path)


@torch.inference_mode()
def main(folder):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    archive = folder / "val2017.zip"
    weights = folder / "ssdlite320.pth"
    check(archive, "4f7e2ccb2866ec5041993c9cf2a952bbed69647b115d0f74da7ce8f4bef82f05")
    check(weights, "a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2")
    model = ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    model.eval()
    config = SSDLite320_MobileNet_V3_Large_Weights.COCO_V1
    transform = config.transforms()
    labels = config.meta["categories"]
    with ZipFile(archive) as images:
        jpgs = sorted(k for k in images.namelist() if k.endswith(".jpg"))
        if len(jpgs) != 5000:
            raise ValueError("Expected COCO val2017")
        for i, name in enumerate(jpgs):
            image = Image.open(BytesIO(images.read(name))).convert("RGB")
            output = model([transform(image)])[0]
            scores = defaultdict(list)
            for j, value in zip(output["labels"].tolist(), output["scores"].tolist()):
                if value >= 0.3 and labels[j] != "N/A":
                    scores[labels[j]].append(value)
            print(json.dumps([int(Path(name).stem), scores], separators=(",", ":")))
            if (i + 1) % 500 == 0:
                sys.stdout.flush()
                print(i + 1, file=sys.stderr, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
