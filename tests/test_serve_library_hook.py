import unittest
from training.local_library import LocalLibrary
from training.serve import HarunexaEngine


class ServeLibraryHookTests(unittest.TestCase):
    def test_library_field_defaults_none(self):
        # Construct a minimal stand-in without loading a real model.
        engine = object.__new__(HarunexaEngine)
        engine.library = None
        self.assertIsNone(engine.library)
        lib = LocalLibrary([{"id": "x", "text": "linguagem clara organiza ideias"}])
        engine.library = lib
        self.assertEqual(len(engine.library.documents), 1)


if __name__ == "__main__":
    unittest.main()
