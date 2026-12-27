from unittest import TestCase
from computer_engine.ci.pipewire_abi_check import pw_symbols

class TestPipewireAbi(TestCase):
    def test_exports_and_undefined_are_distinct(self):
        table = """
          70: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND pw_stream_connect
          71: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND pw_init
          72: 0000000000010000    12 FUNC    GLOBAL DEFAULT   14 pw_init
          73: 0000000000010020    12 FUNC    WEAK   PROTECTED 14 spa_get
          74: 0000000000010030    12 FUNC    LOCAL  DEFAULT   14 pw_hidden
          75: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND malloc@GLIBC_2.14 (2)
          76: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND pw_versioned@PW_1.1 (3)
        """
        self.assertEqual(pw_symbols(table,undefined=True),{"pw_stream_connect","pw_init","pw_versioned@PW_1.1"})
        self.assertEqual(pw_symbols(table,undefined=False),{"pw_init","spa_get"})
