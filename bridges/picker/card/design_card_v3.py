#!/usr/bin/env python3
"""design_card_v3.py SPEC.json [n]: design_card_v2.py for designs of gen_bridge_v3.py (folder designs_v3), with the three parts of test_design_v3.py on the buffer that keeps the newest reading.
Run as design_card_v2.py: cd ~/Imago-Unicell-score/s-core, then  nix shell nixpkgs#openocd -c python3 .../card/design_card_v3.py .../specs/NAME.json"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import gen_bridge_v3, test_design_v3, design_card_v2 as X; X.G = gen_bridge_v3
if __name__ == "__main__": sys.exit(X.main())
