"""在无界面的 Blender 中打开近街母版，只另存到新版本目录。"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
if __name__=='__main__':
    studio=Path(__file__).resolve().parent
    root,label=sys.argv[sys.argv.index('--')+1:]
    assert label.isascii() and label.isalnum()
    sys.path[:0]=[str(studio),str(Path(root)/'Tools')]
    from exchange12 import build
    build(label,studio.parent)
