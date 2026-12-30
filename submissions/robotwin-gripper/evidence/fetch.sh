#!/usr/bin/env bash
# Fetch original public inputs into a fresh working directory.
set -euo pipefail
rev=c971390b50c863002dccf0f62c28890bacb5336c
for file in blocks_ranking_rgb.py blocks_ranking_size.py _base_task.py \
  robot/robot.py utils/rand_create_actor.py utils/transforms.py
do
  curl -fL --retry 3 --create-dirs -o "RoboTwin/envs/$file" \
    "https://raw.githubusercontent.com/RoboTwin-Platform/RoboTwin/$rev/envs/$file"
done
asset=3dc3b798668feb99ac61cc9086d84cbcc3d79186
base="https://huggingface.co/datasets/TianxingChen/RoboTwin2.0/resolve/$asset"
curl -fL --retry 3 -o embodiments.zip "$base/embodiments.zip"
for task in rgb size
do
  curl -fL --retry 3 -o "$task.zip" \
    "$base/dataset/blocks_ranking_$task/aloha-agilex_clean_50.zip"
done
sha256sum -c <<'SUMS'
85ffeff55a5066def5931224a85cfa3f8abaa1fbf779bd17789a7fb3f85bc789  embodiments.zip
3752a61e42081ce64e3d3d76b5634836904bced29007b6cec8f3bfa12b4d6387  rgb.zip
da55764f0b61a0a4ba2ddb6b6cf8577b96246937bb3621d6d3eace8842ac51e8  size.zip
SUMS
unzip embodiments.zip 'embodiments/aloha-agilex/config.yml' \
  'embodiments/aloha-agilex/urdf/arx5_description_isaac.urdf' \
  'embodiments/aloha-agilex/urdf/aloha_maniskill_sim/meshes/*.STL'
