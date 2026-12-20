import io, json, os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import java2horizon as c

class TestSanitize(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(c.sanitize_id("My-Mod"), "my_mod")
    def test_leading_digit(self):
        self.assertEqual(c.sanitize_id("123mod"), "m_123mod")
    def test_empty(self):
        self.assertEqual(c.sanitize_id(""), "mod")
    def test_truncate(self):
        self.assertEqual(len(c.sanitize_id("a"*100)), 64)

class TestParseFabric(unittest.TestCase):
    def test_basic(self):
        data = json.dumps({"id":"mymod","name":"My Mod","version":"1.0.0","description":"desc","authors":["Alice"],"icon":"icon.png"})
        info = c.parse_fabric(data.encode())
        self.assertEqual(info["id"], "mymod")
        self.assertEqual(info["name"], "My Mod")
        self.assertEqual(info["authors"], ["Alice"])

class TestParseForge(unittest.TestCase):
    def test_basic(self):
        text = 'modId="mymod"\ndisplayName="My Mod"\ndescription="desc"\nauthors="Alice, Bob"\nversion="1.0.0"\nlogoFile="logo.png"\n'
        info = c.parse_forge_toml(text)
        self.assertEqual(info["id"], "mymod")
        self.assertEqual(info["name"], "My Mod")
        self.assertEqual(info["authors"], ["Alice", "Bob"])

class TestConvert(unittest.TestCase):
    def make_jar(self, tmp):
        path = os.path.join(tmp, "mod.jar")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("fabric.mod.json", json.dumps({"id":"testmod","name":"Test Mod","version":"1.2.3","description":"A test","authors":["Dev"]}))
            z.writestr("assets/testmod/blockstates/foo.json", "{}")
            z.writestr("data/testmod/recipes/bar.json", "{}")
        return path

    def test_convert_produces_hmod(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = self.make_jar(tmp)
            out = os.path.join(tmp, "out.hmod")
            c.convert(jar, out)
            self.assertTrue(os.path.exists(out))
            with zipfile.ZipFile(out) as z:
                names = z.namelist()
                self.assertIn("horizon-mod.toml", names)
                self.assertTrue(any(n.startswith("assets/testmod/") for n in names))
                self.assertTrue(any(n.startswith("data/testmod/") for n in names))
                manifest = z.read("horizon-mod.toml").decode()
                self.assertIn('id = "testmod"', manifest)
                self.assertIn('api = "0.2"', manifest)

    def test_code_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "mod.jar")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("fabric.mod.json", json.dumps({"id":"codemod","name":"Code Mod","version":"1.0.0"}))
                z.writestr("com/example/Foo.class", "x")
            out = os.path.join(tmp, "out.hmod")
            # capture stdout
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                c.convert(path, out)
            self.assertIn("WARNING", buf.getvalue())

if __name__ == "__main__":
    unittest.main()
