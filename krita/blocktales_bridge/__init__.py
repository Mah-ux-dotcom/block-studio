from .bridge import BlockTalesBridge
from krita import Krita

Krita.instance().addExtension(BlockTalesBridge(Krita.instance()))
