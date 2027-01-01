#!/usr/bin/env bash
# Makes a Linux computer with an NVIDIA card ready for our work. Everything lasting goes to ~/farm; run it again after the container was replaced.
set -euo pipefail
BLENDER=blender-4.5.10-linux-x64                                       # the same as in .github/workflows/build.yml
SHA=198a4248b38899af661aa9241cebd746394eaddbfafbeb53152440de80b118f7
mkdir -p ~/farm && cd ~/farm
if [ -e /usr/local/share/nvidia/nvoptix.bin ] && [ ! -e /usr/share/nvidia/nvoptix.bin ]; then   # OptiX looks for its denoiser only there
  sudo mkdir -p /usr/share/nvidia && sudo ln -s /usr/local/share/nvidia/nvoptix.bin /usr/share/nvidia/nvoptix.bin
fi
sudo apt-get update -qq > /dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -qq -y --no-install-recommends curl xz-utils unzip rsync python3-venv libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libgl1 libegl1 libgomp1 > /dev/null
if [ ! -x blender/blender ]; then
  curl -fsSL --retry 3 -o blender.tar.xz "https://download.blender.org/release/Blender4.5/$BLENDER.tar.xz"
  echo "$SHA  blender.tar.xz" | sha256sum --check --quiet
  mkdir -p blender && tar -xf blender.tar.xz -C blender --strip-components 1
  rm blender.tar.xz
fi
[ -d python ] || python3 -m venv python
python/bin/pip install --quiet --disable-pip-version-check numpy==2.5.5 scipy==1.18.1 pillow==12.2.0
blender/blender --version | head -1
