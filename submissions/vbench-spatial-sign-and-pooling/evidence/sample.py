"""Make PRIVATE sheets for the prespecified AI visual check. Never upload the sheets."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

MODELS = ("lavie", "modelscope", "videocrafter-09", "cogvideo")
DIM = "spatial_relationship"
DIRECTIONS = ("on the left of", "on the right of", "on the top of", "on the bottom of")


def selected(model, prompt):
    digest = hashlib.sha256(f"v1/{model}/{prompt}".encode()).digest()
    return divmod(int.from_bytes(digest[:8], "big") % 80, 16)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("videos", type=Path, help="parent of four model folders")
    parser.add_argument("out", type=Path, help="private output, no redistribution")
    parser.add_argument("--models", type=int, nargs="+", choices=range(1, 5), default=[1, 2, 3, 4])
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from vbench.utils import load_video
    from PIL import Image, ImageDraw, ImageFont
    import torch
    torch.set_num_threads(2)
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    raw = (args.source / "vbench" / "VBench_full_info.json").read_bytes()
    prompts = [p for p in json.loads(raw) if DIM in p["dimension"]]
    assert len(prompts) == 84
    font = ImageFont.load_default(size=18)
    for model in args.models:
        folder = args.videos / MODELS[model-1]
        ext = ".gif" if model == 4 else ".mp4"
        rows = []
        for p, pr in enumerate(prompts, 1):
            v, t = selected(model, p)
            filename = folder / (pr["prompt_en"] + "-" + str(v) + ext)
            image = load_video(str(filename), num_frames=16)[t].permute(1, 2, 0)
            frame = image.contiguous().to(torch.uint8).numpy()
            k = pr["auxiliary_info"][DIM][DIM]
            direction = DIRECTIONS.index(k["relationship"])
            key = [model, p, v, t, hashlib.sha256(frame.tobytes()).hexdigest()]
            rows.append(key)
            local = (p - 1) % 12
            if local == 0:
                sheet = Image.new("RGB", (3 * 392, 4 * 302), "#12171a")
                draw = ImageDraw.Draw(sheet)
            x, y = (local % 3)*392, (local//3)*302
            label = f'{p:02}  {k["object_a"]}  {["LEFT", "RIGHT", "ABOVE", "BELOW"][direction]}  {k["object_b"]}'
            draw.text((x+8, y+3), label, font=font, fill="#ffffff")
            tile = Image.fromarray(frame)
            tile.thumbnail((384, 268))
            sheet.paste(tile, (x+(392-tile.width)//2, y+27+(268-tile.height)//2))
            if local == 11:
                sheet.save(args.out / f"private-{model}-{(p-1)//12+1}.png")
        with (args.out / f"sample-{model}.csv").open("w", encoding="ascii", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["model","prompt","video","frame","rgb_sha256"])
            w.writerows(rows)
        print("sampled", len(rows), "images", flush=True)


if __name__ == "__main__":
    main()
