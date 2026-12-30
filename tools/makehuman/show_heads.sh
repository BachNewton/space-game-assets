#!/bin/bash
# renders and checks the test heads: show_heads.sh <out prefix> [names]
cd "$(dirname "$0")/.."; PYTHONUTF8=1 python run_blender.py makehuman/heads.py "$@" 2>&1 | grep -E "HEAD|Error|line|waited" | cut -c1-900
python - "$1" <<'P'
import sys
from PIL import Image
p=[Image.open(f'{sys.argv[1]}_{n}.png').convert('RGB') for n in('front','three','side','back')]; im=Image.new('RGB',(p[0].width,440*4)); [im.paste(q,(0,440*i)) for i,q in enumerate(p)]; im.save(sys.argv[1]+'_all.png')
P
