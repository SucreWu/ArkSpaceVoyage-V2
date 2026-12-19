"""在独立关卡生成前检查资源类型，并为主材质写入可修改的 UE 节点。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from shading import *
audit()
foreground()
people()
receivers()
